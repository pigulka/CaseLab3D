"""FIX278W1710: uporządkowany ekran startowy kreatora.

Bazuje na wydzielonym kreatorze FIX278W1130.

W1746B3Z1A19: Kreator 2.0 korzysta już z osobnego, czystego silnika
obliczeń wymiarów, materiału, inteligentnego podziału oraz profilu RIDGE.
Klasyczny Kreator pozostaje w osobnym module i nie jest modyfikowany.
"""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_app.ui_state_manager import io_adapter as _ui_io_adapter
io_fs = _ui_io_adapter()
from copy import deepcopy
import math
import sys

from .wizard2_transaction import begin_wizard_transaction, rollback_wizard_transaction
import tkinter as tk
from tkinter import ttk, messagebox

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
PROJECTS_DIR = _domain_symbol("caselab_app.foundation", "PROJECTS_DIR")
safe_filename = _domain_symbol("caselab_app.foundation", "safe_filename")
from .wizard2_engine import (
    RIDGE_CLOSURE_NAME,
    TECH_PROFILE_NAMES,
    TECH_PROFILE_STANDARD,
    compute_core_geometry,
    ridge_closure_profile,
)
from .wizard2_preset_library import (
    USB_C_PRESET,
    MICRO_USB_PRESET,
    DB9_PRESET,
    LIGHTPIPE_PRESET,
    DEFAULT_DISPLAY_PRESET,
    DEFAULT_VENT_LID_PRESET,
    DEFAULT_VENT_SIDE_PRESET,
    DEFAULT_DECOR_LID_PRESET,
    DEFAULT_DECOR_SIDE_PRESET,
    display_preset_names,
    ventilation_preset_names,
    ventilation_preset_envelope,
    decorative_preset_names,
    decorative_preset_envelope,
    display_geometry,
    preset_envelope,
    instantiate_library_preset,
)
from .wizard2_display_bridge import (
    lid_display_assembly_envelope,
    lid_display_project_params,
)
from .wizard2_layout import (
    LayoutItem,
    SurfaceBounds,
    local_to_project,
    project_to_local,
    plan_layout,
)
from .wizard2_layout_preview import (
    SURFACE_ORDER,
    build_preview_scene,
    canvas_to_local,
    local_to_canvas,
    surface_choices,
)
from .wizard2_layout_edit import (
    align_positions,
    distribute_positions,
    translate_positions,
)
from .wizard2_layout_snap import snap_translation
from .wizard2_layout_dimensions import build_dynamic_dimensions, dimension_summary
from .wizard2_panel_bridge import slide_panel_vertical_geometry, slide_panel_vertical_issues
from .wizard2_theme_kit import (
    DEFAULT_CASE_THEME_KIT,
    case_theme_kit_names,
    case_theme_kit_components,
    case_theme_component_envelope,
)
from .wizard2_riveted_crate import (
    normalize_riveted_crate_selection,
    riveted_crate_summary,
)
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
riveted_crate_profile_names = _domain_symbol("caselab_core.riveted_theme_kit", "profile_names")
from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
enclosure_theme_names = _domain_symbol("caselab_core.enclosure_theme_system", "theme_names")
enclosure_theme_variants = _domain_symbol("caselab_core.enclosure_theme_system", "theme_variants")
enclosure_theme_default_variant = _domain_symbol("caselab_core.enclosure_theme_system", "default_variant")
normalize_enclosure_theme_selection = _domain_symbol("caselab_core.enclosure_theme_system", "normalize_theme_selection")
enclosure_theme_summary = _domain_symbol("caselab_core.enclosure_theme_system", "theme_summary")
enclosure_selector_preset_names = _domain_symbol("caselab_core.enclosure_theme_system", "selector_preset_names")
enclosure_selector_preset_description = _domain_symbol("caselab_core.enclosure_theme_system", "selector_preset_description")
enclosure_selector_motif_names = _domain_symbol("caselab_core.enclosure_theme_system", "selector_motif_names")
enclosure_selector_default_motif = _domain_symbol("caselab_core.enclosure_theme_system", "selector_default_motif")
enclosure_selector_motif_description = _domain_symbol("caselab_core.enclosure_theme_system", "selector_motif_description")
enclosure_selector_style_names = _domain_symbol("caselab_core.enclosure_theme_system", "selector_style_names")
enclosure_selector_default_style = _domain_symbol("caselab_core.enclosure_theme_system", "selector_default_style")
enclosure_selector_style_description = _domain_symbol("caselab_core.enclosure_theme_system", "selector_style_description")
enclosure_selector_resolve = _domain_symbol("caselab_core.enclosure_theme_system", "selector_resolve")
enclosure_selector_from_theme = _domain_symbol("caselab_core.enclosure_theme_system", "selector_from_theme")
from .wizard2_preset_catalog import (
    CATALOG_CATEGORIES,
    CATEGORY_DISPLAY,
    CATEGORY_VENT,
    CATEGORY_DECOR,
    CATEGORY_THEME,
    catalog_names,
    build_preset_preview,
    build_theme_preview,
    primitive_outline_points,
)
from .wizard2_bridge_audit import (
    DisplayBridgeExpectation,
    audit_bridge,
    make_preset_expectation,
)
from .wizard2_bridge_manifest import build_bridge_manifest
from .wizard2_edit_state import (
    WIZARD2_OWNED_FIELD,
    capture_wizard2_edit_state,
    manual_overrides_from_state,
    normalize_wizard2_edit_state,
)


def open_new_case_wizard_v2(app, *, edit_mode=False, initial_state=None):
    """Kreator 2.0 — stabilny generator obudowy.

    W1746B3Z1A40 rozszerza A39 o pakiet INDUSTRIAL RIVET: 16 nowych compoundów nitowanych w kategorii Ozdobniki. A39 nadal zapewnia graficzny katalog aktywnej biblioteki presetów. A38 nadal zapewnia kompletne zestawy motywu całej obudowy. Motywy
    są odczytywane z design_theme + case_kit_role aktywnej biblioteki i mogą
    niezależnie objąć LID/FRONT/BACK/LEFT/RIGHT. Każda rola przechodzi przez
    wspólny planer, Most 2.0, manifest i reopen. A37 nadal zapewnia biblioteczne
    ozdobniki, A36 wentylacje, a A35 pozostaje bazą STABLE. Zachowano poprawkę mostu Z kieszeni panelu wsuwanego i kontrakt
    Most 2.0 ↔ ponowna edycja i blokuje zaakceptowanie zmian, których formularz
    Kreatora nie potrafiłby później odtworzyć 1:1. W1746B3Z1A33 dodaje
    dynamiczne wymiary zaznaczenia w podglądzie 2D:
    odległości do bezpiecznych krawędzi, najbliższe odstępy element-element oraz
    clearance względem wymaganego odstępu planera. W1746B3Z1A32 pozwala
    ponownie otworzyć istniejący projekt w Kreatorze 2.0, zachowuje pełny stan
    formularza/override'ów i aktualizuje projekt bez dublowania
    geometrii Kreatora. Ręcznie dodane Otwory/Napisy są zachowywane w trybie A32.
    W1746B3Z1A30 utrwala zweryfikowaną migawkę mostu Kreator 2.0 → CaseLab
    w pliku projektu, dzięki czemu zgodność może być sprawdzona także po ponownym
    otwarciu. A29 nadal wykonuje natychmiastowy self-check i domyka użycie
    efektywnej biblioteki także dla pojedynczego OLED/TFT LID.
    A28 zachowuje round-trip USB-C / Micro USB / DB9 / light-pipe, A27 synchronizuje
    cały zespół OLED/TFT, a A26 zapewnia SNAP podczas
    przeciągania. Sztywna grupa przyciąga się do bezpiecznych krawędzi/środka,
    osi i krawędzi innych elementów oraz sąsiedztwa z odstępem planera.
    Edytowane są wyłącznie pozycje preferowane; wynik końcowy i kolizje nadal
    liczy wspólny planer A22.
    Na etapie foundation zachowuje zgodność funkcjonalną z kreatorem klasycznym;
    kolejne zmiany silnika będą wykonywane wyłącznie tutaj.
    """
    # A28: jedno źródło definicji presetów. ``project_core.presets`` wskazuje
    # ten sam efektywny katalog (fabryczne + nadpisania użytkownika), którego
    # używa główna zakładka Otwory. Planer i finalny zapis muszą czytać z niego.
    wizard2_preset_service = getattr(getattr(app, "project_core", None), "presets", None)
    # A32: w trybie edycji stan pochodzi z pliku projektu, nie z pamięci
    # ostatnio otwartego kreatora. Projekty A30/A31 mogą wejść jako migracja.
    initial_state = normalize_wizard2_edit_state(initial_state) if edit_mode else None
    legacy_edit_mode = bool(edit_mode and initial_state and initial_state.get("migrated_from_legacy"))

    if getattr(app, "_new_case_wizard_open", False):
        try:
            existing = app._new_case_wizard_window
            # R9.3A4: Kreator pracuje jako duże narzędzie projektowe. Przy
            # ponownym wywołaniu przywracamy go od razu w stanie maksymalnym.
            try:
                existing.state("zoomed")
                _refit = getattr(app, "_wizard2_fit_work_area", None)
                if callable(_refit):
                    existing.after(150, _refit)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            existing.lift()
            existing.focus_force()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return

    win = tk.Toplevel(app)
    app._new_case_wizard_open = True
    app._new_case_wizard_window = win
    win.title("Kreator 2.0 — edycja istniejącego projektu" if edit_mode else "Kreator 2.0 — nowa obudowa")
    win.geometry("1180x880")
    win.minsize(960, 740)
    win.transient(app)

    def _fit_wizard_into_work_area():
        """R9.12G: okno nie może wchodzić pod pasek zadań Windows.

        Na części konfiguracji ``state('zoomed')`` dla okna podrzędnego
        (transient) daje okno wysokie na cały ekran - dolny pasek przycisków
        („Utwórz projekt”, „Wykonaj obudowę”) lądował pod paskiem zadań.
        Jeśli okno wystaje poza obszar roboczy, ustawiamy je dokładnie w nim.
        """
        try:
            from caselab_ui.window_geometry import (
                fit_geometry_to_work_area,
                window_overflows_work_area,
                windows_work_area,
            )
            work = windows_work_area()
            if work is None:
                return
            win.update_idletasks()
            if not window_overflows_work_area(
                root_x=int(win.winfo_rootx()), root_y=int(win.winfo_rooty()),
                width=int(win.winfo_width()), height=int(win.winfo_height()), work=work,
            ):
                return
            border = max(0, int(win.winfo_rootx()) - int(win.winfo_x())) or 8
            title = max(0, int(win.winfo_rooty()) - int(win.winfo_y())) or 31
            try:
                win.state("normal")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            win.minsize(min(960, max(320, work.width - 2 * border)),
                        min(740, max(240, work.height - title - border)))
            win.geometry(fit_geometry_to_work_area(work, border=border, title=title))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    app._wizard2_fit_work_area = _fit_wizard_into_work_area

    def _maximize_wizard_window():
        """R9.3A4: pokaż Kreator 2.0 na całym dostępnym ekranie.

        Na Windows ``state('zoomed')`` daje zwykłe zmaksymalizowane okno
        (z paskiem tytułu i możliwością przywrócenia). Fallback zachowuje
        maksymalny użyteczny rozmiar również na backendach Tk bez ``zoomed``.
        R9.12G: po maksymalizacji sprawdzamy, czy okno mieści się w obszarze
        roboczym (bez paska zadań).
        """
        try:
            win.state("zoomed")
            win.after(150, _fit_wizard_into_work_area)
            return
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            sw = max(int(win.winfo_screenwidth()), 960)
            sh = max(int(win.winfo_screenheight()), 740)
            win.geometry(f"{sw}x{sh}+0+0")
            win.after(150, _fit_wizard_into_work_area)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # Po utworzeniu kontrolek Toplevel jest już zmapowany i Windows poprawnie
    # interpretuje stan zoomed. Nie używamy borderless/fullscreen — użytkownik
    # zachowuje pasek tytułu, minimalizację i możliwość przywrócenia okna.
    win.after_idle(_maximize_wizard_window)

    def on_close():
        app._new_case_wizard_open = False
        # A39: katalog jest nie-modalnym dzieckiem Kreatora. Zamknięcie
        # Kreatora nie może zostawić osieroconego okna katalogu.
        try:
            _catalog = getattr(app, "_wizard2_preset_catalog_window", None)
            if _catalog is not None and _catalog.winfo_exists():
                _catalog.destroy()
            app._wizard2_preset_catalog_window = None
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            app._new_case_wizard_state = {key: var.get() for key, var in vars_.items()}
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            body_canvas.unbind_all("<MouseWheel>")
            body_canvas.unbind_all("<Button-4>")
            body_canvas.unbind_all("<Button-5>")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        win.destroy()

    win.protocol("WM_DELETE_WINDOW", on_close)

    vars_ = {
        "project_type": tk.StringVar(value="Elektronika / płytka PCB"),
        "construction_mode_wizard": tk.StringVar(value="klasyczna BODY + LID"),
        "template": tk.StringVar(value="DB9 + USB-C PCB"),
        "material": tk.StringVar(value="PETG"),
        # W1746B3Z1A20: profil dokładności drukarki niezależny od materiału.
        "technology_profile_wizard": tk.StringVar(value=TECH_PROFILE_STANDARD),
        "technology_auto_clearances_wizard": tk.BooleanVar(value=True),
        # Zajętość modułu TFT/OLED pod LID jest analizowana w Z przez silnik 2.0.
        "display_auto_space_wizard": tk.BooleanVar(value=True),
        "display_module_depth_wizard": tk.StringVar(value="5.0"),
        "display_inside_clearance_wizard": tk.StringVar(value="1.0"),
        # W1746B3Z1A21: aktywne okno OLED/TFT pochodzi z biblioteki presetów.
        "display_preset_wizard": tk.StringVar(value=DEFAULT_DISPLAY_PRESET),
        # A36: wentylacja LID/ściany korzysta z tej samej biblioteki presetów co CaseLab.
        "vent_lid_preset_wizard": tk.StringVar(value=DEFAULT_VENT_LID_PRESET),
        "vent_side_preset_wizard": tk.StringVar(value=DEFAULT_VENT_SIDE_PRESET),
        # A37: ozdobniki LID/ściany również pochodzą z aktywnej biblioteki CaseLab.
        "decor_lid_preset_wizard": tk.StringVar(value=DEFAULT_DECOR_LID_PRESET),
        "decor_side_preset_wizard": tk.StringVar(value=DEFAULT_DECOR_SIDE_PRESET),
        # A38: kompletne zestawy LID/FRONT/BACK/SIDE pochodzą z metadanych
        # design_theme + case_kit_role tej samej biblioteki co główny CaseLab.
        "theme_kit_name_wizard": tk.StringVar(value=DEFAULT_CASE_THEME_KIT),
        # A47: nadrzędny system motywów obudowy. Motyw jest niezależny od
        # lokalnych ozdobników A38 i od ręcznej tapety/tekstury ściany.
        "universal_theme_enabled_wizard": tk.BooleanVar(value=False),
        "universal_theme_name_wizard": tk.StringVar(value="WOOD HI-FI / AUDIO TOWER"),
        "universal_theme_variant_wizard": tk.StringVar(value=enclosure_theme_default_variant("WOOD HI-FI / AUDIO TOWER")),
        "universal_theme_lid_wizard": tk.BooleanVar(value=True),
        "universal_theme_front_wizard": tk.BooleanVar(value=True),
        "universal_theme_back_wizard": tk.BooleanVar(value=True),
        "universal_theme_left_wizard": tk.BooleanVar(value=True),
        "universal_theme_right_wizard": tk.BooleanVar(value=True),
        "universal_theme_bottom_wizard": tk.BooleanVar(value=False),
        # A50: ruchomy ekran jest opcjonalnym rozszerzeniem rodzin LAB / CONSOLE.
        "tilting_display_enabled_wizard": tk.BooleanVar(value=False),
        "tilting_display_auto_fit_wizard": tk.BooleanVar(value=True),
        "tilting_display_mode_wizard": tk.StringVar(value="PODNIESIONY"),
        "tilting_display_angle_wizard": tk.StringVar(value="35"),
        "tilting_display_position_wizard": tk.StringVar(value="AUTO"),
        "tilting_display_window_w_wizard": tk.StringVar(value="38"),
        "tilting_display_window_h_wizard": tk.StringVar(value="18"),
        "tilting_display_panel_margin_wizard": tk.StringVar(value="6"),
        "tilting_display_panel_thickness_wizard": tk.StringVar(value="2.2"),
        "tilting_display_support_width_wizard": tk.StringVar(value="4"),
        "tilting_display_cable_slot_w_wizard": tk.StringVar(value="8"),
        "tilting_display_cable_slot_h_wizard": tk.StringVar(value="2.4"),
        "tilting_display_lock_notch_wizard": tk.BooleanVar(value=True),
        "tilting_display_hinge_pin_d_wizard": tk.StringVar(value="2.4"),
        "tilting_display_hinge_clearance_wizard": tk.StringVar(value="0.25"),
        "tilting_display_mount_hole_d_wizard": tk.StringVar(value="3.0"),
        "tilting_display_mount_mode_wizard": tk.StringVar(value="AUTO"),
        "tilting_display_retainer_thickness_wizard": tk.StringVar(value="1.8"),
        "tilting_display_retainer_screw_d_wizard": tk.StringVar(value="2.0"),
        "tilting_display_retainer_clearance_wizard": tk.StringVar(value="0.30"),
        "tilting_display_retainer_overlap_wizard": tk.StringVar(value="1.6"),
        "tilting_display_pcb_clearance_wizard": tk.StringVar(value="0.30"),
        "tilting_display_locator_enabled_wizard": tk.BooleanVar(value=True),
        "tilting_display_locator_clearance_wizard": tk.StringVar(value="0.18"),
        "tilting_display_strain_relief_enabled_wizard": tk.BooleanVar(value=True),
        "tilting_display_lid_integration_mode_wizard": tk.StringVar(value="ZLICOWANY Z LID"),
        "tilting_display_lid_flush_gap_wizard": tk.StringVar(value="0.45"),
        "tilting_display_hinge_motion_clearance_wizard": tk.StringVar(value="0.40"),
        # A46: pola pozostają w migawce Kreatora wyłącznie dla zgodności ze
        # starszymi projektami. A47 zastępuje osobny panel RIVETED w UI.
        "riveted_crate_enabled_wizard": tk.BooleanVar(value=False),
        "riveted_crate_profile_wizard": tk.StringVar(value="STANDARD"),
        "riveted_crate_skin_wizard": tk.BooleanVar(value=True),
        "riveted_crate_edge_wizard": tk.BooleanVar(value=True),
        "riveted_crate_seam_wizard": tk.BooleanVar(value=True),
        "riveted_crate_lid_wizard": tk.BooleanVar(value=True),
        "riveted_crate_front_wizard": tk.BooleanVar(value=True),
        "riveted_crate_back_wizard": tk.BooleanVar(value=True),
        "riveted_crate_left_wizard": tk.BooleanVar(value=True),
        "riveted_crate_right_wizard": tk.BooleanVar(value=True),
        "riveted_crate_bottom_wizard": tk.BooleanVar(value=False),
        # W1746B3Z1A22: planer 2D rozmieszcza elementy na wybranej powierzchni
        # i wykrywa kolizje jeszcze przed utworzeniem projektu.
        "wizard2_auto_layout": tk.BooleanVar(value=True),
        "wizard2_collision_margin": tk.StringVar(value="2.0"),
        "wizard2_edge_margin": tk.StringVar(value="3.0"),
        # W1746B3Z1A26: ręczne przeciąganie może przyciągać sztywną grupę
        # do bezpiecznych osi/krawędzi i innych elementów.
        "wizard2_snap_enabled": tk.BooleanVar(value=True),
        "wizard2_snap_tolerance": tk.StringVar(value="1.0"),
        "wizard2_snap_guides": tk.BooleanVar(value=True),
        # A33: wymiary są warstwą informacyjną; nie wpływają na pozycje ani walidację.
        "wizard2_dynamic_dimensions": tk.BooleanVar(value=True),
        "closure": tk.StringVar(value="Śruby M3"),
        "pcb_mount": tk.StringVar(value="Słupki z otworami"),
        "front_panel_mount": tk.StringVar(value="wpuszczany od przodu"),
        "back_panel_mount": tk.StringVar(value="wpuszczany od przodu"),
        "title": tk.StringVar(value="Nowa obudowa"),
        "board_w": tk.StringVar(value="66"),
        "board_l": tk.StringVar(value="80"),
        "board_th": tk.StringVar(value="2"),
        "board_h": tk.StringVar(value="14"),
        "side_margin": tk.StringVar(value="2"),
        "top_margin": tk.StringVar(value="10"),
        "bottom_margin": tk.StringVar(value="2"),
        # FIX250J: osobne pole dla elementów pod PCB.
        # Przy wsuwanej płytce kreator automatycznie dobiera wysokość słupków,
        # żeby dolna krawędź szczeliny była powyżej tych elementów.
        "pcb_under_h": tk.StringVar(value="4"),
        # FIX256A: płaski LiPo pod PCB w kreatorze.
        "battery_lipo_enabled_wizard": tk.BooleanVar(value=False),
        "battery_lipo_w_wizard": tk.StringVar(value="35"),
        "battery_lipo_l_wizard": tk.StringVar(value="50"),
        "battery_lipo_h_wizard": tk.StringVar(value="6"),
        "battery_lipo_clearance_wizard": tk.StringVar(value="0.8"),
        "battery_lipo_x_wizard": tk.StringVar(value="0"),
        "battery_lipo_y_wizard": tk.StringVar(value="0"),
        "battery_lipo_auto_raise_pcb_wizard": tk.BooleanVar(value=True),
        "battery_lipo_tray_enabled_wizard": tk.BooleanVar(value=True),
        "battery_lipo_tray_wall_wizard": tk.StringVar(value="1.2"),
        "battery_lipo_tray_h_wizard": tk.StringVar(value="1.2"),
        "battery_lipo_tray_gap_wizard": tk.StringVar(value="0.6"),
        "battery_lipo_tray_end_stops_wizard": tk.BooleanVar(value=True),
        "battery_lipo_wire_channel_wizard": tk.BooleanVar(value=False),
        "battery_lipo_wire_channel_side_wizard": tk.StringVar(value="BACK"),
        "battery_lipo_wire_channel_w_wizard": tk.StringVar(value="6"),
        # FIX259M: pełna obsługa kieszeni/wnęki LiPo już z kreatora.
        "battery_lipo_pocket_enabled_wizard": tk.BooleanVar(value=False),
        "battery_lipo_pocket_wall_wizard": tk.StringVar(value="3.0"),
        "battery_lipo_pocket_h_wizard": tk.StringVar(value="8.0"),
        "battery_lipo_pocket_gap_wizard": tk.StringVar(value="0.6"),
        "battery_lipo_pocket_wire_holes_wizard": tk.BooleanVar(value=False),
        "battery_lipo_pocket_wire_hole_side_wizard": tk.StringVar(value="LEFT"),
        "battery_lipo_pocket_wire_hole_d_wizard": tk.StringVar(value="2.2"),
        "battery_lipo_pocket_wire_hole_spacing_wizard": tk.StringVar(value="6.0"),
        "battery_lipo_hatch_enabled_wizard": tk.BooleanVar(value=False),
        "battery_lipo_hatch_screw_enabled_wizard": tk.BooleanVar(value=True),
        "slide_posts_auto": tk.BooleanVar(value=True),
        # FIX253Z: zmienne kreatora dla automatycznych słupków z otworem pod PCB.
        # FIX253Y dodawał kontrolki, ale brakowało tych kluczy w vars_, co blokowało otwarcie kreatora.
        "hole_posts_auto": tk.BooleanVar(value=True),
        "pcb_post_edge_margin": tk.StringVar(value="5"),
        # FIX250O: przesunięcie PCB/słupków w osi FRONT-BACK oraz cienki panel tylny.
        # Przy złączu DB9 wystającym z przodu np. 6 mm płytka musi być cofnięta do BACK,
        # a słupki muszą przesunąć się razem z PCB.
        "pcb_y_offset": tk.StringVar(value="0"),
        "connector_offset_auto": tk.BooleanVar(value=True),
        "front_connector_overhang": tk.StringVar(value="6.0"),
        "back_connector_overhang": tk.StringVar(value="0.0"),
        # FIX250U: docelowe luzy złączy do paneli. Kreator nie zostawia już
        # pełnego marginesu Y przy złączach, tylko ustawia PCB tak, aby
        # czoło DB9 i krawędź USB-C były blisko odpowiednich paneli.
        "front_connector_target_gap": tk.StringVar(value="1.2"),
        "back_connector_target_gap": tk.StringVar(value="1.2"),
        "thin_back_panel": tk.BooleanVar(value=True),
        "thin_back_panel_th": tk.StringVar(value="1.2"),
        # FIX251P: panele blisko końca PCB — boczne szyny i wolny środek ramki.
        "front_panel_near_pcb": tk.BooleanVar(value=True),
        "back_panel_near_pcb": tk.BooleanVar(value=True),
        "front_panel_center_relief_w": tk.StringVar(value="auto"),
        "back_panel_center_relief_w": tk.StringVar(value="auto"),
        # FIX251L: luz panelu ustawiany bezpośrednio w kreatorze,
        # żeby ostrzeżenie audytu można było poprawić przed utworzeniem projektu.
        "panel_clearance_wizard": tk.StringVar(value="0.35"),
        # FIX255C: wypustki wciskane paneli dostępne już w kreatorze.
        # Wpisz liczbę 0, 2 albo 4. 0 wyłącza wypustki; wypustki są generowane tylko w ramce panelu, czyli tam gdzie body ma materiał.
        "panel_press_tab_count_wizard": tk.StringVar(value="4"),
        "panel_press_tab_w_wizard": tk.StringVar(value="2.4"),
        "panel_press_tab_h_wizard": tk.StringVar(value="2.4"),
        "panel_press_tab_depth_wizard": tk.StringVar(value="1.2"),
        "panel_press_tab_clearance_wizard": tk.StringVar(value="0.25"),
        "wall": tk.StringVar(value="2"),
        # FIX251I: grubości ścianek można ustawić już w kreatorze.
        # Domyślnie używana jest jedna wspólna wartość, ale po zaznaczeniu
        # „Osobne ścianki” kreator wpisuje osobne grubości FRONT/BACK/LEFT/RIGHT.
        "wall_individual": tk.BooleanVar(value=False),
        "wall_front_wizard": tk.StringVar(value="2"),
        "wall_back_wizard": tk.StringVar(value="2"),
        "wall_left_wizard": tk.StringVar(value="2"),
        "wall_right_wizard": tk.StringVar(value="2"),
        "corner_r": tk.StringVar(value="5"),
        "post_h": tk.StringVar(value="10"),
        "post_d": tk.StringVar(value="7"),
        "post_offset": tk.StringVar(value="8"),
        "lid_rim_inset_wizard": tk.StringVar(value="1.0"),
        # FIX250E: elementy startowe domyślnie są wyłączone.
        # Użytkownik sam zaznacza, co ma zostać dodane do nowego projektu.
        "usb_c": tk.BooleanVar(value=False),
        "micro_usb": tk.BooleanVar(value=False),
        "power": tk.BooleanVar(value=False),
        "ethernet": tk.BooleanVar(value=False),
        "db9": tk.BooleanVar(value=False),
        "cable": tk.BooleanVar(value=False),
        "led": tk.BooleanVar(value=False),
        # W1746B3Z1A21: parametryczny light-pipe z tej samej biblioteki co główny program.
        "lightpipe": tk.BooleanVar(value=False),
        "button": tk.BooleanVar(value=False),
        "switch_rect": tk.BooleanVar(value=False),
        "oled": tk.BooleanVar(value=False),
        "vent_lid": tk.BooleanVar(value=False),
        "vent_side": tk.BooleanVar(value=False),
        "decor_lid": tk.BooleanVar(value=False),
        "decor_side": tk.BooleanVar(value=False),
        # A38: powierzchnie zestawu motywu są niezależne; SIDE ma osobno LEFT/RIGHT,
        # dzięki czemu każdą część można później przeciągnąć w podglądzie 2D.
        "theme_lid": tk.BooleanVar(value=False),
        "theme_front": tk.BooleanVar(value=False),
        "theme_back": tk.BooleanVar(value=False),
        "theme_left": tk.BooleanVar(value=False),
        "theme_right": tk.BooleanVar(value=False),
        "sensor_holes": tk.BooleanVar(value=False),
        "front_panel": tk.BooleanVar(value=False),
        "back_panel": tk.BooleanVar(value=False),
        "pcb_holder": tk.BooleanVar(value=True),
        "dividers": tk.BooleanVar(value=False),
        "mounting_holes": tk.BooleanVar(value=False),
        "text_label": tk.BooleanVar(value=False),
        "io_labels": tk.BooleanVar(value=False),
        # FIX251N: ilości elementów startowych. Domyślnie każdy zaznaczony element dodaje 1 sztukę/zestaw.
        "usb_c_count": tk.StringVar(value="1"),
        "micro_usb_count": tk.StringVar(value="1"),
        "power_count": tk.StringVar(value="1"),
        "ethernet_count": tk.StringVar(value="1"),
        "db9_count": tk.StringVar(value="1"),
        "cable_count": tk.StringVar(value="1"),
        "led_count": tk.StringVar(value="1"),
        "lightpipe_count": tk.StringVar(value="1"),
        "button_count": tk.StringVar(value="1"),
        "switch_rect_count": tk.StringVar(value="1"),
        "oled_count": tk.StringVar(value="1"),
        "vent_lid_count": tk.StringVar(value="1"),
        "vent_side_count": tk.StringVar(value="1"),
        "decor_lid_count": tk.StringVar(value="1"),
        "decor_side_count": tk.StringVar(value="1"),
        "sensor_holes_count": tk.StringVar(value="1"),
        "mounting_holes_count": tk.StringVar(value="1"),
        "text_label_count": tk.StringVar(value="1"),
        # FIX250G: przy elementach startowych można wskazać ścianę.
        # Domyślne ściany zostają zgodne ze starszym zachowaniem kreatora.
        "usb_c_wall": tk.StringVar(value="front"),
        "micro_usb_wall": tk.StringVar(value="front"),
        "switch_wall": tk.StringVar(value="front"),
        "power_wall": tk.StringVar(value="back"),
        "ethernet_wall": tk.StringVar(value="back"),
        "db9_wall": tk.StringVar(value="back"),
        "cable_wall": tk.StringVar(value="back"),
        "led_wall": tk.StringVar(value="lid"),
        "lightpipe_wall": tk.StringVar(value="lid"),
        "button_wall": tk.StringVar(value="lid"),
        "oled_wall": tk.StringVar(value="lid"),
        "text_label_wall": tk.StringVar(value="lid"),
        "vent_side_wall": tk.StringVar(value="left"),
        "vent_lid_wall": tk.StringVar(value="lid"),
        "decor_side_wall": tk.StringVar(value="right"),
        "decor_lid_wall": tk.StringVar(value="lid"),
        "theme_lid_wall": tk.StringVar(value="lid"),
        "theme_front_wall": tk.StringVar(value="front"),
        "theme_back_wall": tk.StringVar(value="back"),
        "theme_left_wall": tk.StringVar(value="left"),
        "theme_right_wall": tk.StringVar(value="right"),
        # FIX250E: parametry umieszczenia elementów startowych.
        # Wartość "środek" oznacza automatyczny środek odpowiedniej ściany.
        "usb_c_x": tk.StringVar(value="0"),
        "usb_c_z": tk.StringVar(value="środek"),
        "micro_usb_x": tk.StringVar(value="0"),
        "micro_usb_z": tk.StringVar(value="środek"),
        "switch_x": tk.StringVar(value="0"),
        "switch_z": tk.StringVar(value="środek"),
        "power_x": tk.StringVar(value="0"),
        "power_z": tk.StringVar(value="środek"),
        "ethernet_x": tk.StringVar(value="0"),
        "ethernet_z": tk.StringVar(value="środek"),
        "db9_x": tk.StringVar(value="0"),
        "db9_z": tk.StringVar(value="środek"),
        "cable_x": tk.StringVar(value="0"),
        "cable_z": tk.StringVar(value="środek"),
        "led_x": tk.StringVar(value="0"),
        "led_y": tk.StringVar(value="0"),
        "lightpipe_x": tk.StringVar(value="0"),
        "lightpipe_y": tk.StringVar(value="0"),
        "button_x": tk.StringVar(value="0"),
        "button_y": tk.StringVar(value="0"),
        "oled_x": tk.StringVar(value="0"),
        "oled_y": tk.StringVar(value="0"),
        "vent_lid_x": tk.StringVar(value="0"),
        "vent_lid_y": tk.StringVar(value="0"),
        "vent_side_x": tk.StringVar(value="0"),
        "vent_side_z": tk.StringVar(value="środek"),
        "decor_lid_x": tk.StringVar(value="0"),
        "decor_lid_y": tk.StringVar(value="0"),
        "decor_side_x": tk.StringVar(value="0"),
        "decor_side_z": tk.StringVar(value="środek"),
        # A38: domyślne kotwice zestawu są środkiem każdej powierzchni.
        "theme_lid_x": tk.StringVar(value="0"),
        "theme_lid_y": tk.StringVar(value="0"),
        "theme_front_x": tk.StringVar(value="0"),
        "theme_front_z": tk.StringVar(value="środek"),
        "theme_back_x": tk.StringVar(value="0"),
        "theme_back_z": tk.StringVar(value="środek"),
        "theme_left_x": tk.StringVar(value="0"),
        "theme_left_z": tk.StringVar(value="środek"),
        "theme_right_x": tk.StringVar(value="0"),
        "theme_right_z": tk.StringVar(value="środek"),
        "text_label_text": tk.StringVar(value=""),
        "text_label_x": tk.StringVar(value="0"),
        "text_label_y": tk.StringVar(value="środek"),
        # FIX250H: parametry startowych paneli front/back w kreatorze.
        # "auto" oznacza rozsądny wymiar z aktualnej obudowy.
        "front_panel_x_wizard": tk.StringVar(value="0"),
        "front_panel_z_wizard": tk.StringVar(value="środek"),
        "front_panel_w_wizard": tk.StringVar(value="auto"),
        "front_panel_h_wizard": tk.StringVar(value="auto"),
        "back_panel_x_wizard": tk.StringVar(value="0"),
        "back_panel_z_wizard": tk.StringVar(value="środek"),
        "back_panel_w_wizard": tk.StringVar(value="auto"),
        "back_panel_h_wizard": tk.StringVar(value="auto"),
        # FIX252U: tryb interpretacji pola Z panelu w kreatorze.
        # "środek" zachowuje dotychczasowe działanie; "dół" pozwala wpisywać
        # wysokość początku panelu od dołu body.
        "panel_z_mode_wizard": tk.StringVar(value="środek"),
    }

    # A32: istniejący projekt odtwarza własny zapisany stan Kreatora.
    # Dla nowego projektu zachowujemy dotychczasowe zachowanie A18-A31.
    if edit_mode and isinstance(initial_state, dict):
        saved_wizard_state = initial_state.get("vars", {})
    else:
        saved_wizard_state = getattr(app, "_new_case_wizard_state", None)
    if isinstance(saved_wizard_state, dict):
        for key, value in saved_wizard_state.items():
            var = vars_.get(key)
            if var is None:
                continue
            try:
                var.set(value)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    root = ttk.Frame(win, padding=14)
    root.pack(fill="both", expand=True)
    root.columnconfigure(0, weight=1)
    root.rowconfigure(1, weight=1)

    header = ttk.Frame(root)
    header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
    header.columnconfigure(0, weight=1)
    ttk.Label(
        header,
        text=("Kreator 2.0 — edycja istniejącego projektu" if edit_mode else "Kreator 2.0 — nowa obudowa"),
        font=("Segoe UI", 16, "bold"),
    ).grid(row=0, column=0, sticky="w")
    ttk.Label(
        header,
        text=(
            "Edytujesz projekt utworzony przez Kreator 2.0. Zastosowanie zmian przeliczy geometrię Kreatora bez dublowania elementów."
            if edit_mode else
            "Najpierw wybierz zastosowanie i konstrukcję. Kolejne sekcje zachowują pełne ustawienia techniczne."
        ),
        foreground="#52606D",
    ).grid(row=1, column=0, sticky="w", pady=(2, 0))

    # FIX250F: przewijany środek kreatora.
    # W FIX250E parametry położenia były dopisane, ale na mniejszych ekranach
    # mogły znaleźć się poza widocznym obszarem okna.
    body_canvas = tk.Canvas(root, highlightthickness=0, borderwidth=0)
    body_scroll = ttk.Scrollbar(root, orient="vertical", command=body_canvas.yview)
    body_canvas.configure(yscrollcommand=body_scroll.set)
    body_canvas.grid(row=1, column=0, sticky="nsew")
    body_scroll.grid(row=1, column=1, sticky="ns")
    root.columnconfigure(1, weight=0)

    body = ttk.Frame(body_canvas)
    body_window = body_canvas.create_window((0, 0), window=body, anchor="nw")
    # R9.3A5: po maksymalizacji wykorzystaj szerokość ekranu zamiast
    # ściskać prawą kolumnę z długimi opisami. Lewa część zawiera listy
    # elementów/presetów, prawa parametry liczbowe; proporcja 3:2 daje
    # czytelne etykiety przy 1366/1536/1920 px bez poziomego scrolla.
    body.columnconfigure(0, weight=3, minsize=720)
    body.columnconfigure(1, weight=2, minsize=500)

    def _wizard_body_configure(_event=None):
        try:
            body_canvas.configure(scrollregion=body_canvas.bbox("all"))
            body_canvas.itemconfigure(body_window, width=body_canvas.winfo_width())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _wizard_canvas_configure(event=None):
        try:
            body_canvas.itemconfigure(body_window, width=event.width if event else body_canvas.winfo_width())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _wizard_mousewheel(event):
        try:
            delta = -1 if getattr(event, "delta", 0) > 0 else 1
            if sys.platform == "darwin":
                delta = -int(getattr(event, "delta", 0))
            body_canvas.yview_scroll(delta, "units")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    body.bind("<Configure>", _wizard_body_configure)
    body_canvas.bind("<Configure>", _wizard_canvas_configure)
    body_canvas.bind_all("<MouseWheel>", _wizard_mousewheel)
    body_canvas.bind_all("<Button-4>", lambda e: body_canvas.yview_scroll(-1, "units"))
    body_canvas.bind_all("<Button-5>", lambda e: body_canvas.yview_scroll(1, "units"))

    # R9.3A5: nowy Kreator zawsze zaczyna od sekcji 1. Maksymalizacja/ponowne
    # przeliczenie scrollregionu nie może zostawić użytkownika w połowie formularza.
    def _wizard_scroll_to_top():
        try:
            body_canvas.update_idletasks()
            body_canvas.yview_moveto(0.0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    win.after_idle(_wizard_scroll_to_top)
    win.after(120, _wizard_scroll_to_top)

    # FIX278W1710: czytelny ekran startowy zamiast trzech małych pól listy.
    start_panel = ttk.LabelFrame(body, text="1. Wybierz punkt startowy", padding=12)
    start_panel.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
    start_panel.columnconfigure(0, weight=1)
    start_panel.columnconfigure(1, weight=1)

    project_descriptions = {
        "Elektronika / płytka PCB": "Obudowa dopasowana do PCB, z mocowaniami, złączami i kontrolą luzów.",
        "Pudełko uniwersalne": "Prosta obudowa bez obowiązkowej płytki i automatycznych słupków PCB.",
        "Organizer z przegrodami": "Pojemnik techniczny z możliwością dodania przegród i komór.",
        "Okrągła obudowa": "Korpus kołowy z parametrami średnicy i okrągłym podglądem.",
    }
    project_types = list(project_descriptions)
    project_card_widgets = {}
    _CARD_RADIO_STYLE = "CaseLabWizardCard.TRadiobutton"
    _CARD_RADIO_ACTIVE_STYLE = "CaseLabWizardCardActive.TRadiobutton"
    try:
        _card_style = ttk.Style(start_panel)
        _card_style.configure(_CARD_RADIO_STYLE, font=("Segoe UI", 10, "normal"))
        _card_style.configure(_CARD_RADIO_ACTIVE_STYLE, font=("Segoe UI", 10, "bold"))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    cards = ttk.Frame(start_panel)
    cards.grid(row=0, column=0, columnspan=2, sticky="ew")
    for col in range(4):
        cards.columnconfigure(col, weight=1)

    def refresh_start_cards(*_args):
        selected = vars_["project_type"].get()
        for value, widgets in project_card_widgets.items():
            active = value == selected
            try:
                widgets[0].configure(relief="solid" if active else "groove", borderwidth=2 if active else 1)
                # R9.12D: ttk.Radiobutton nie ma opcji -font; pogrubienie idzie przez styl.
                widgets[1].configure(style=_CARD_RADIO_ACTIVE_STYLE if active else _CARD_RADIO_STYLE)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        start_description_var.set(project_descriptions.get(selected, ""))

    for col, value in enumerate(project_types):
        card = ttk.Frame(cards, padding=8, relief="groove", borderwidth=1)
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 4, 0))
        radio = ttk.Radiobutton(card, text=value, variable=vars_["project_type"], value=value, command=refresh_start_cards)
        radio.pack(anchor="w")
        short = ttk.Label(card, text=project_descriptions[value], wraplength=300, foreground="#52606D", justify="left")
        short.pack(anchor="w", fill="x", pady=(5, 0))
        project_card_widgets[value] = (card, radio)

    start_description_var = tk.StringVar()
    ttk.Label(start_panel, textvariable=start_description_var, foreground="#1D4ED8", font=("Segoe UI", 9, "bold")).grid(
        row=1, column=0, columnspan=2, sticky="w", pady=(8, 8)
    )

    settings_row = ttk.Frame(start_panel)
    settings_row.grid(row=2, column=0, columnspan=2, sticky="ew")
    settings_row.columnconfigure(1, weight=1)
    settings_row.columnconfigure(3, weight=1)
    settings_row.columnconfigure(5, weight=1)
    ttk.Label(settings_row, text="Konstrukcja").grid(row=0, column=0, sticky="w", padx=(0, 6))
    ttk.Combobox(settings_row, textvariable=vars_["construction_mode_wizard"], values=["klasyczna BODY + LID", "2 połówki poziome"], state="readonly", width=24).grid(row=0, column=1, sticky="ew", padx=(0, 14))
    ttk.Label(settings_row, text="Szablon").grid(row=0, column=2, sticky="w", padx=(0, 6))
    ttk.Combobox(settings_row, textvariable=vars_["template"], values=["DB9 + USB-C PCB", "Uniwersalna PCB", "ESP32 / USB-C", "TM5400", "OLED w pokrywce", "18650 + ładowarka", "Czujnik mini"], state="readonly", width=22).grid(row=0, column=3, sticky="ew", padx=(0, 14))
    ttk.Label(settings_row, text="Nazwa projektu").grid(row=0, column=4, sticky="w", padx=(0, 6))
    ttk.Entry(settings_row, textvariable=vars_["title"]).grid(row=0, column=5, sticky="ew")
    refresh_start_cards()

    left = ttk.LabelFrame(body, text="2. Zawartość, zamknięcie i panele", padding=8)
    left.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(0, 6))
    # FIX251K: parametry PCB są wysoko po prawej stronie.
    right = ttk.LabelFrame(body, text="3. Parametry PCB, obudowy i druk", padding=8)
    right.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(0, 6))
    # FIX252D: rozmiary paneli są widoczne od razu w kreatorze,
    # bez przewijania do sekcji położenia elementów startowych.
    # R9.3A6: sekcje w lewej kolumnie mają rozłączne wiersze grid.
    # Panel FRONT/BACK = row 5, Elementy/Style = row 6, a Silnik 2.0 zaczyna się
    # dopiero od row 7. Wcześniej Separator/Silnik współdzieliły row 5/6 i
    # fizycznie przecinały pola Panel FRONT oraz sekcję Styl obudowy.
    panel_size_quick = ttk.LabelFrame(left, text="Wielkość paneli FRONT / BACK", padding=6)
    panel_size_quick.grid(row=5, column=0, columnspan=2, sticky="ew", padx=(0, 0), pady=(6, 0))
    for _c in range(9):
        panel_size_quick.columnconfigure(_c, weight=1 if _c in (2, 4, 6, 8) else 0)

    ttk.Label(panel_size_quick, text="Z panelu jako:").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=(0, 3))
    z_mode_frame = ttk.Frame(panel_size_quick)
    z_mode_frame.grid(row=0, column=1, columnspan=8, sticky="w", pady=(0, 3))
    ttk.Radiobutton(z_mode_frame, text="środek", variable=vars_["panel_z_mode_wizard"], value="środek").pack(side="left", padx=(0, 10))
    ttk.Radiobutton(z_mode_frame, text="dół panelu", variable=vars_["panel_z_mode_wizard"], value="dół").pack(side="left")
    panel_quick_summary_var = tk.StringVar(value="FRONT/BACK: wpisz Z i H, aby zobaczyć dół/górę panelu oraz limit pokrywki.")

    def _fmt_panel_mm(value):
        try:
            return f"{float(value):.1f}".rstrip("0").rstrip(".")
        except Exception:
            return str(value)

    def _wizard_panel_limit_summary():
        try:
            v = computed_values()
            body_h = float(v.get("case_h", 0.0) or 0.0)
            bottom_h = float(v.get("bottom", 0.0) or 0.0)
            if vars_["closure"].get() == RIDGE_CLOSURE_NAME:
                lid_rim_h = 2.0  # wysokość pióra/rowka RIDGE, nie klasycznego rantu LID
            else:
                lid_rim_h = 5.0 if vars_["closure"].get() in ["Na wcisk od góry", "Nasadzana na górną krawędź", "Pokrywka rant"] else 4.0
            try:
                top_clear = float(str(app.entries.get("panel_guide_top_clearance").get()).replace(",", "."))
            except Exception:
                top_clear = 0.8
            lid_block = lid_rim_h if vars_["closure"].get() != "Bez śrub" else 0.0
            z_min = max(bottom_h, 0.0)
            z_max = max(body_h - lid_block - max(top_clear, 0.0), z_min)
            return v, z_min, z_max, lid_block, top_clear
        except Exception:
            return {}, 0.0, 0.0, 0.0, 0.8

    def _wizard_panel_metrics(prefix):
        v, z_min, z_max, _lid_block, _top_clear = _wizard_panel_limit_summary()
        auto_h = min(float(v.get("case_h", 26.0) or 26.0) - 8.0, 24.0)
        try:
            h = parse_auto_mm(f"{prefix}_panel_h_wizard", auto_h)
        except Exception:
            h = auto_h
        try:
            raw_z = str(vars_[f"{prefix}_panel_z_wizard"].get()).strip().lower().replace(",", ".")
            center_default = (z_min + z_max) / 2.0 if z_max > z_min else float(v.get("case_h", 26.0) or 26.0) / 2.0
            if raw_z in ("", "środek", "srodek", "center", "centre", "auto"):
                z = center_default
                mode_used = "środek auto"
            else:
                value = float(raw_z)
                if str(vars_["panel_z_mode_wizard"].get()).strip().lower().startswith("d"):
                    z = value + h / 2.0
                    mode_used = "dół"
                else:
                    z = value
                    mode_used = "środek"
        except Exception:
            z = (z_min + z_max) / 2.0 if z_max > z_min else 0.0
            mode_used = "?"
        return z, h, z - h / 2.0, z + h / 2.0, z_min, z_max, mode_used

    def update_panel_quick_summary(*_args):
        try:
            parts = []
            for side, prefix in [("FRONT", "front"), ("BACK", "back")]:
                if not bool(vars_.get(f"{prefix}_panel", tk.BooleanVar(value=False)).get()):
                    continue
                z, h, bot, top, z_min, z_max, mode_used = _wizard_panel_metrics(prefix)
                parts.append(
                    f"{side}: dół={_fmt_panel_mm(bot)} góra={_fmt_panel_mm(top)} "
                    f"(Z={_fmt_panel_mm(z)}, H={_fmt_panel_mm(h)}, tryb Z: {mode_used})"
                )
            _v, z_min, z_max, lid_block, top_clear = _wizard_panel_limit_summary()
            limit_txt = f"bezpieczny zakres={_fmt_panel_mm(z_min)}..{_fmt_panel_mm(z_max)} mm"
            if lid_block > 0:
                limit_txt += f"; pokrywka zabiera {_fmt_panel_mm(lid_block)} mm + luz {_fmt_panel_mm(top_clear)} mm"
            panel_quick_summary_var.set((" | ".join(parts) + " | " if parts else "") + limit_txt)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def add_panel_size_quick(row, title, prefix, tip_key):
        lbl = ttk.Label(panel_size_quick, text=title)
        lbl.grid(row=row, column=0, sticky="w", padx=(0, 6), pady=2)
        try:
            app.attach_field_tooltip(lbl, "Pozycja i rozmiar panelu w kreatorze. X/Z ustawiają środek panelu, W/H mogą być liczbą w mm albo auto.")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        ttk.Label(panel_size_quick, text="X").grid(row=row, column=1, sticky="e")
        ex = ttk.Entry(panel_size_quick, textvariable=vars_[f"{prefix}_panel_x_wizard"], width=7, justify="right")
        ex.grid(row=row, column=2, sticky="w", padx=(2, 8))
        ttk.Label(panel_size_quick, text="Z").grid(row=row, column=3, sticky="e")
        ez = ttk.Entry(panel_size_quick, textvariable=vars_[f"{prefix}_panel_z_wizard"], width=7, justify="right")
        ez.grid(row=row, column=4, sticky="w", padx=(2, 8))
        ttk.Label(panel_size_quick, text="W").grid(row=row, column=5, sticky="e")
        ew = ttk.Entry(panel_size_quick, textvariable=vars_[f"{prefix}_panel_w_wizard"], width=7, justify="right")
        ew.grid(row=row, column=6, sticky="w", padx=(2, 8))
        ttk.Label(panel_size_quick, text="H").grid(row=row, column=7, sticky="e")
        eh = ttk.Entry(panel_size_quick, textvariable=vars_[f"{prefix}_panel_h_wizard"], width=7, justify="right")
        eh.grid(row=row, column=8, sticky="w", padx=(2, 0))
        for widget in (ex, ez, ew, eh):
            try:
                app.attach_field_tooltip(widget, "Pozycja i rozmiar panelu w kreatorze. X/Z ustawiają środek panelu, W/H mogą być liczbą w mm albo auto.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            widget.bind("<KeyRelease>", lambda event=None: (update_panel_quick_summary(), update_summary()))
            widget.bind("<FocusOut>", lambda event=None: (update_panel_quick_summary(), update_summary()))

    add_panel_size_quick(1, "Panel FRONT", "front", "front_panel_pos")
    add_panel_size_quick(2, "Panel BACK", "back", "back_panel_pos")
    ttk.Label(panel_size_quick, textvariable=panel_quick_summary_var, foreground="#475569", wraplength=760).grid(row=3, column=0, columnspan=9, sticky="ew", pady=(4, 0))
    update_panel_quick_summary()

    # FIX251M/FIX252D: Elementy startowe są nadal wysoko, ale pod szybkimi wymiarami paneli.
    features = ttk.LabelFrame(left, text="2. Elementy startowe", padding=6)
    features.grid(row=6, column=0, columnspan=2, sticky="ew", padx=(0, 0), pady=(8, 0))
    summary = ttk.LabelFrame(body, text="4. Podsumowanie", padding=8)
    summary.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=(0, 0), pady=(4, 0))
    summary.rowconfigure(0, weight=1)
    summary.rowconfigure(1, weight=0)
    summary.columnconfigure(0, weight=1)

    wizard_tips = {
        "construction_mode_wizard": "Wybiera konstrukcję tworzoną przez Kreator 2.0. Dwie połówki poziome używają silnika podziału 2.0: zaczyna od środka, ale gdy szew przecina strefę PCB/elementów, przesuwa go do najbliższej bezpiecznej wysokości.",
        "project_type": "Wybiera ogólny charakter projektu. Elektronika tworzy PCB i mocowania; pudełko/organizer nie wymuszają płytki ani słupków PCB.",
        "template": "Szybki zestaw startowy. Po wyborze szablonu kreator ustawia typowe wymiary i elementy, ale możesz je potem ręcznie zmienić.",
        "title": "Nazwa projektu. Trafi też jako propozycja nazwy pliku i, jeśli zaznaczysz napis, na pokrywkę.",
        "closure": "Sposób zamknięcia pokrywki. Kreator 2.0 ma również RIDGE — sztywny próg: aktualny system czterech szerokich progów LEFT/RIGHT z dopasowanymi gniazdami i korektą 0.10 mm. RIDGE automatycznie wybiera konstrukcję dwóch poziomych połówek.",
        "pcb_mount": "Mocowanie PCB. Opcja 'Wsuwana płytka w słupki' ustawia domyślnie wsuwanie płytki od FRONT do BACK: tylne słupki mają szczeliny otwarte w stronę FRONT.",
        "front_panel_mount": "Sposób osadzenia panelu front. Tryb wsuwany od góry tworzy prowadnice/kieszeń panelu.",
        "back_panel_mount": "Sposób osadzenia panelu back. Tryb wsuwany od góry tworzy prowadnice/kieszeń panelu.",
        "board_w": "Szerokość płytki PCB w osi X. Od tego kreator liczy szerokość obudowy i pozycje mocowań.",
        "board_l": "Długość płytki PCB w osi Y, czyli kierunek FRONT-BACK. Przy wsuwaniu płytka domyślnie wchodzi od frontu do tyłu.",
        "board_th": "Grubość płytki PCB. Dla typowych płytek przyjmij 1.6 mm; wpływa na wysokość szczeliny w słupkach/uchwytach.",
        "board_h": "Maksymalna wysokość elementów na płytce, np. złącza, przekaźniki, kondensatory. Od tego zależy wysokość obudowy.",
        "side_margin": "Luz po bokach płytki. Zwiększ, jeśli potrzebujesz miejsca na przewody, złącza albo słupki.",
        "top_margin": "Zapas nad najwyższymi elementami do pokrywki. Zwiększ, jeśli przewody lub złącza są wysokie.",
        "bottom_margin": "Grubość podstawy / bottom, czyli fizyczna grubość dna obudowy. Nie wpisuj tu wysokości elementów pod PCB — do tego służy osobne pole 'Elementy pod PCB'.",
        "pcb_under_h": "Najwyższy element znajdujący się pod PCB. Przy wsuwanej płytce kreator dobiera wysokość słupków jako ta wartość + zapas druku.",
        "pcb_y_offset": "Przesunięcie PCB i słupków w osi FRONT-BACK. W trybie auto jest liczone z wystawania złączy i docelowych luzów do paneli; wartość dodatnia przesuwa PCB do BACK.",
        "connector_offset_auto": "Automatycznie liczy długość obudowy i przesunięcie PCB tak, aby czoło złącza FRONT oraz złącze BACK były blisko paneli, zamiast zostawiać pełny margines Y.",
        "front_connector_overhang": "Ile złącze wystaje poza przednią krawędź PCB. Dla Twojego DB9 wpisz około 6 mm.",
        "back_connector_overhang": "Ile złącze wystaje poza tylną krawędź PCB. Dla USB-C równo z płytką wpisz 0 mm.",
        "front_connector_target_gap": "Docelowy luz między czołem wystającego złącza FRONT, np. DB9, a wewnętrzną płaszczyzną panelu/frontu. Typowo 1.0–1.5 mm.",
        "back_connector_target_gap": "Docelowy luz między tylną krawędzią PCB/złączem USB-C a wewnętrzną płaszczyzną panelu BACK. Typowo 1.0–1.5 mm dla cienkiego panelu.",
        "thin_back_panel": "Ustawia cienki panel pod tylną ściankę, blisko krawędzi PCB. Dobre dla USB-C równo z PCB. Uwaga: obecnie grubość panelu jest wspólna dla panelu front/back.",
        "thin_back_panel_th": "Grubość cienkiego panelu, zwykle 1.0–1.5 mm. Domyślnie 1.2 mm.",
        "front_panel_near_pcb": "Włącza tryb panelu FRONT blisko PCB: belki/stop panelu są dzielone na boki, a środek zostaje wolny dla płytki lub DB9.",
        "back_panel_near_pcb": "Włącza tryb panelu BACK blisko PCB: belki/stop panelu są dzielone na boki, a środek zostaje wolny dla płytki lub USB-C.",
        "front_panel_center_relief_w": "Szerokość wolnego środka ramki FRONT. Wpisz auto, aby kreator użył szerokości PCB + zapas.",
        "back_panel_center_relief_w": "Szerokość wolnego środka ramki BACK. Wpisz auto, aby kreator użył szerokości PCB + zapas.",
        "panel_clearance_wizard": "Główny luz montażowy panelu we wpuście, wycięciu lub prowadnicach. Audyt porównuje tę wartość z zaleceniem dla materiału; dla PETG/ABS zwykle 0.4–0.5 mm.",
        "slide_posts_auto": "Gdy zaznaczone i wybrane jest 'Wsuwana płytka w słupki', kreator sam ustawia wysokość słupków, odsunięcie słupków i wysokość szczeliny pod PCB.",
        "hole_posts_auto": "Gdy zaznaczone i wybrane jest 'Słupki z otworami', kreator ustawia cztery słupki automatycznie pod obrysem PCB zamiast w narożnikach obudowy.",
        "pcb_post_edge_margin": "Odsunięcie środka słupka z otworem od krawędzi PCB. Po utworzeniu projektu można skorygować każdy słupek ręcznie.",
        "wall": "Wspólna grubość wszystkich ścianek obudowy. Gdy 'Osobne ścianki' jest wyłączone, ta wartość trafia na FRONT/BACK/LEFT/RIGHT. Dla FDM zwykle 2.0–2.8 mm; PETG/ABS dobrze zaczynać od około 2.4 mm.",
        "wall_individual": "Włącz, jeśli chcesz w kreatorze ustawić osobno grubość przedniej, tylnej, lewej i prawej ścianki. Przydatne, gdy panel lub złącze wymaga cieńszej/solidniejszej ściany.",
        "wall_front_wizard": "Grubość ścianki FRONT ustawiana przez kreator. Używana tylko przy włączonej opcji 'Osobne ścianki'.",
        "wall_back_wizard": "Grubość ścianki BACK ustawiana przez kreator. Używana tylko przy włączonej opcji 'Osobne ścianki'.",
        "wall_left_wizard": "Grubość lewej ścianki ustawiana przez kreator. Używana tylko przy włączonej opcji 'Osobne ścianki'.",
        "wall_right_wizard": "Grubość prawej ścianki ustawiana przez kreator. Używana tylko przy włączonej opcji 'Osobne ścianki'.",
        "corner_r": "Promień narożników. Większy promień daje łagodniejszą obudowę i zwykle lepszy wydruk.",
        "post_h": "Wysokość słupków PCB. Przy wsuwanej płytce określa poziom dolnej części szczeliny.",
        "post_d": "Średnica słupków PCB. Przy szczelinach nie ustawiaj zbyt małej wartości, bo słupek osłabnie.",
        "post_offset": "Odsunięcie słupków od narożników obudowy. Za duża wartość może przesunąć słupki zbyt blisko środka.",
        "lid_rim_inset_wizard": "Wsunięcie rantu pokrywki od krawędzi LID. Musi być większe od zera; domyślnie 1.0 mm, żeby rant nie zaczynał się dokładnie na krawędzi pokrywki.",
        "material": "Materiał druku. Kreator 2.0 łączy materiał z profilem dokładności drukarki i dobiera osobne luzy dla paneli, ramki TFT oraz elementów wciskanych.",
        "technology_profile_wizard": "Profil dokładności FDM. Standard = wartości bazowe materiału; Dokładny = około 15% mniejsze luzy; Luźny montaż = około 20% większe luzy. RIDGE pozostaje na własnym sprawdzonym profilu i nie jest skalowany.",
        "technology_auto_clearances_wizard": "Gdy włączone, silnik 2.0 dobiera luz ogólny, panelu i ramki TFT z materiału oraz profilu FDM. Wyłączenie pozostawia ręczny luz panelu z formularza.",
        "display_auto_space_wizard": "Gdy pojedynczy OLED/TFT jest na LID, Kreator 2.0 automatycznie rezerwuje w wysokości obudowy miejsce na moduł i chroni tę strefę przed linią podziału.",
        "display_module_depth_wizard": "Rzeczywista głębokość modułu wyświetlacza pod wewnętrzną powierzchnią LID. Nie jest to głębokość kieszeni w plastiku, tylko zajętość elektroniki w osi Z.",
        "display_inside_clearance_wizard": "Wolna przestrzeń pod modułem TFT/OLED do najwyższego elementu wewnątrz obudowy.",
        "display_preset_wizard": "Wybiera aktywne okno OLED/TFT bezpośrednio ze wspólnej biblioteki presetów CaseLab. Kreator 2.0 używa tej samej definicji do obliczeń i do utworzenia projektu.",
        "usb_c": "Dodaje zaokrąglony otwór USB-C. Ścianę wybierasz niżej w sekcji pozycji elementów startowych.",
        "micro_usb": "Dodaje mniejszy otwór serwisowy Micro USB. Ścianę wybierasz niżej.",
        "power": "Dodaje okrągły otwór zasilania DC. Ścianę wybierasz niżej.",
        "ethernet": "Dodaje większy otwór RJ45/Ethernet. Ścianę wybierasz niżej.",
        "db9": "Dodaje komplet DB9 PCB wg rysunku: otwór D-sub 17.8 x 9.2 mm oraz dwa otwory śrub Ø3.2 z rozstawem 25 mm. Ścianę wybierasz niżej.",
        "cable": "Dodaje przepust przewodu. Ścianę wybierasz niżej.",
        "led": "Dodaje zwykły otwór LED. Domyślnie LID, ale możesz wybrać inną ścianę.",
        "lightpipe": "Dodaje parametryczny light-pipe z biblioteki CaseLab. Otwór, przezroczysta wkładka i czarny holder korzystają z jednej definicji; luz otworu bierze profil FDM Kreatora 2.0.",
        "button": "Dodaje okrągły otwór przycisku. Domyślnie LID, ale możesz wybrać inną ścianę.",
        "switch_rect": "Dodaje prostokątny/zaokrąglony otwór przełącznika. Ścianę wybierasz niżej.",
        "oled": "Dodaje okno OLED/TFT. Domyślnie LID; jeśli wybierzesz inną ścianę, kreator doda zwykły otwór okna na tej ścianie.",
        "vent_lid": "Dodaje na LID wybrany kompatybilny preset kategorii Wentylacja z aktywnej biblioteki CaseLab. AUTO-layout rezerwuje jego rzeczywistą obwiednię.",
        "vent_side": "Dodaje wybrany kompatybilny preset kategorii Wentylacja na FRONT/BACK/LEFT/RIGHT albo panelu. Geometria i provenance pochodzą ze wspólnej biblioteki.",
        "decor_lid": "Dodaje na LID wybrany preset kategorii Ozdobniki. Zachowuje raised/recess, głębokość i obrót z aktywnej biblioteki CaseLab.",
        "decor_side": "Dodaje ozdobnik biblioteczny na FRONT/BACK/LEFT/RIGHT albo panelu. AUTO-layout pilnuje jego rzeczywistej obwiedni i kolizji z otworami.",
        "theme_kit_name_wizard": "Wybiera kompletny motyw obudowy z aktywnej biblioteki. Zestaw ma role LID/FRONT/BACK/SIDE; każdą powierzchnię można włączyć osobno i później przesunąć w podglądzie 2D.",
        "theme_lid": "Dodaje komponent LID wybranego zestawu motywu. Geometria pochodzi z biblioteki i bierze udział w AUTO-layout.",
        "theme_front": "Dodaje komponent FRONT wybranego zestawu motywu.",
        "theme_back": "Dodaje komponent BACK wybranego zestawu motywu; w fabrycznych kitach jest to zwykle wentylacja.",
        "theme_left": "Dodaje komponent SIDE wybranego motywu na lewej ścianie.",
        "theme_right": "Dodaje komponent SIDE wybranego motywu na prawej ścianie.",
        "universal_theme_enabled_wizard": "Motyw całej obudowy łączy konstrukcję, powierzchnie, układ frontu, ekran, hardware i dekoracje; nie miesza się z lokalnymi ozdobnikami ani ręczną tapetą.",
        "universal_theme_name_wizard": "Rodzina motywu obudowy. WOOD HI-FI tworzy drewniane powierzchnie i front audio; LAB/CONSOLE budują panel przyrządu; RIVETED CRATE używa sprawdzonego backendu industrialnego.",
        "universal_theme_variant_wizard": "Wariant wybranego motywu. Lista zmienia się razem z rodziną motywu.",
        "riveted_crate_enabled_wizard": "Starsza zgodność RIVETED: zachowana tylko do otwierania dawnych migawek Kreatora; nowe projekty używają wspólnego systemu motywów.",
        "riveted_crate_profile_wizard": "Profil A44: LIGHT, STANDARD albo HEAVY. Kreator nie ma osobnej kopii geometrii — korzysta ze wspólnego źródła ustawień A44.",
        "sensor_holes": "Dodaje małe otwory czujnika/dźwięku na pokrywce.",
        "front_panel": "Włącza osobny panel FRONT jako moduł/płytkę panelową. Parametry X/Z/W/H ustawisz niżej w sekcji pozycji elementów startowych.",
        "back_panel": "Włącza osobny panel BACK jako moduł/płytkę panelową. Parametry X/Z/W/H ustawisz niżej w sekcji pozycji elementów startowych.",
        "front_panel_pos": "Panel FRONT: X przesuwa panel lewo/prawo, Z ustawia wysokość środka, W/H to szerokość i wysokość panelu. W/H mogą mieć wartość 'auto'.",
        "back_panel_pos": "Panel BACK: X przesuwa panel lewo/prawo, Z ustawia wysokość środka, W/H to szerokość i wysokość panelu. W/H mogą mieć wartość 'auto'.",
        "dividers": "Dodaje przegrody wewnętrzne. Dobre dla organizerów i pudełek serwisowych.",
        "mounting_holes": "Dodaje otwory montażowe w dnie obudowy.",
        "text_label": "Dodaje napis. Domyślnie LID, ale możesz wybrać ścianę w sekcji pozycji.",
        "io_labels": "Dodaje opisy przy typowych złączach, np. USB-C, DC, LAN, ON/OFF.",
        "start_count": "Ilość sztuk/zestawów danego elementu startowego. Domyślnie 1. Dla wielu sztuk kreator rozsuwa je symetrycznie wokół podanej pozycji X.",
        "usb_c_pos": "Ściana i pozycja otworu USB-C. Możesz wybrać też panel_front albo panel_back. Dla ścian pionowych i paneli druga współrzędna to Z; dla LID/BOTTOM działa jak Y.",
        "micro_usb_pos": "Ściana i pozycja Micro USB. Możesz wpisać mm albo zostawić 'środek'.",
        "lightpipe_pos": "Ściana i pozycja parametrycznego light-pipe z biblioteki. Dla LID/BOTTOM druga współrzędna oznacza Y; dla ścian pionowych Z.",
        "switch_pos": "Ściana i pozycja przełącznika. Domyślnie środek wybranej ściany.",
        "power_pos": "Ściana i pozycja otworu zasilania DC. Domyślnie środek wybranej ściany.",
        "ethernet_pos": "Ściana i pozycja otworu RJ45. Domyślnie środek wybranej ściany.",
        "db9_pos": "Ściana i pozycja kompletu DB9. Możesz wybrać także panel_front/panel_back. X/Z lub X/Y dotyczą środka złącza; śruby są dodawane automatycznie po bokach.",
        "cable_pos": "Ściana i pozycja przepustu przewodu. Domyślnie środek wybranej ściany.",
        "lid_pos": "Ściana i pozycja elementu. Dla LID/BOTTOM używane jest X/Y; dla ścian pionowych X/Z.",
        "text_label_text": "Treść napisu dodawanego przez kreator. Jeśli zostawisz puste, użyta zostanie nazwa projektu.",
        "text_label_pos": "Ściana i pozycja napisu. Dla LID/BOTTOM używane jest X/Y; dla ścian pionowych X/Z.",
    }

    def attach_wizard_tip(widget, key):
        try:
            tip = wizard_tips.get(key)
            if tip:
                app.attach_field_tooltip(widget, tip)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def add_combo(parent, row, label, key, values):
        # R9.3A5: etykiety nie mogą znikać pod polem po prawej. wraplength
        # pozwala dłuższym opisom przejść do drugiego wiersza zamiast je ucinać.
        label_widget = ttk.Label(parent, text=label, justify="left", wraplength=300)
        label_widget.grid(row=row, column=0, sticky="w", pady=3)
        attach_wizard_tip(label_widget, key)
        cb = ttk.Combobox(parent, textvariable=vars_[key], values=values, state="readonly", width=28)
        cb.grid(row=row, column=1, sticky="ew", padx=(10, 0), pady=3)
        attach_wizard_tip(cb, key)
        return cb

    def add_entry(parent, row, label, key, unit="mm"):
        param_key = str(key or "")
        if param_key.endswith("_wizard"):
            param_key = param_key[:-7]
        unit = app.get_param_unit_label(param_key, unit)
        label_widget = ttk.Label(parent, text=label, justify="left", wraplength=300)
        label_widget.grid(row=row, column=0, sticky="w", pady=3)
        attach_wizard_tip(label_widget, key)
        box = ttk.Frame(parent)
        box.grid(row=row, column=1, sticky="ew", padx=(10, 0), pady=3)
        e = ttk.Entry(box, textvariable=vars_[key], width=11, justify="right")
        e.pack(side="left")
        attach_wizard_tip(e, key)
        ttk.Label(box, text=unit, width=4, foreground="#666666").pack(side="left", padx=(6, 0))
        return e

    def add_check(parent, row, label, key):
        cb = ttk.Checkbutton(parent, text=label, variable=vars_[key])
        cb.grid(row=row, column=0, columnspan=2, sticky="w", pady=3)
        attach_wizard_tip(cb, key)
        return cb

    # R9.3A5: jawne minimalne szerokości obu kolumn. Dzięki temu długie nazwy
    # parametrów (np. osobne ścianki, prowadnice paneli, LiPo) pozostają czytelne.
    left.columnconfigure(0, weight=0, minsize=240)
    left.columnconfigure(1, weight=1, minsize=360)
    right.columnconfigure(0, weight=0, minsize=300)
    right.columnconfigure(1, weight=1, minsize=180)

    ttk.Label(left, text="Ustawienia techniczne wybranego wariantu", font=("Segoe UI", 10, "bold")).grid(
        row=0, column=0, columnspan=2, sticky="w", pady=(0, 5)
    )
    closure_combo = add_combo(
        left,
        1,
        "Pokrywka / zamykanie",
        "closure",
        [
            "Śruby M3",
            "Śruby M2.5",
            "Pokrywka rant",
            RIDGE_CLOSURE_NAME,
            "Zatrzaski",
            "Na wcisk od góry",
            "Nasadzana na górną krawędź",
            "Bez śrub",
        ],
    )

    def _wizard2_closure_changed(_event=None):
        # RIDGE jest systemem łączenia dwóch poziomych połówek. Przełączenie
        # wykonujemy jawnie w UI, aby podsumowanie i wynik projektu były spójne.
        if vars_["closure"].get() == RIDGE_CLOSURE_NAME:
            vars_["construction_mode_wizard"].set("2 połówki poziome")
        try:
            update_summary()  # R9.10B: wcześniej nieistniejące refresh_summary()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    closure_combo.bind("<<ComboboxSelected>>", _wizard2_closure_changed, add="+")
    add_combo(
        left,
        2,
        "Mocowanie PCB",
        "pcb_mount",
        ["Słupki z otworami", "Słupki z otworem + tylna podpora", "Wsuwana płytka w słupki", "Uchwyty krawędziowe", "Zatrzaski/klipsy krawędziowe", "Bez mocowania"],
    )
    add_combo(
        left,
        3,
        "Panel front",
        "front_panel_mount",
        ["wpuszczany od przodu", "wpuszczany od środka", "wsuwany od góry"],
    )
    add_combo(
        left,
        4,
        "Panel back",
        "back_panel_mount",
        ["wpuszczany od przodu", "wpuszczany od środka", "wsuwany od góry"],
    )
    ttk.Separator(left, orient="horizontal").grid(row=7, column=0, columnspan=2, sticky="ew", pady=(10, 7))
    ttk.Label(left, text="Silnik 2.0 — druk i zajętość wnętrza", font=("Segoe UI", 9, "bold")).grid(
        row=8, column=0, columnspan=2, sticky="w", pady=(0, 4)
    )
    tech_combo = add_combo(left, 9, "Profil technologiczny", "technology_profile_wizard", list(TECH_PROFILE_NAMES))
    add_check(left, 10, "Auto dobieraj luzy montażowe 2.0", "technology_auto_clearances_wizard")
    add_check(left, 11, "Auto uwzględniaj TFT/OLED w wysokości", "display_auto_space_wizard")
    add_entry(left, 12, "Głębokość modułu TFT/OLED", "display_module_depth_wizard")
    add_entry(left, 13, "Luz pod modułem TFT/OLED", "display_inside_clearance_wizard")
    display_combo = add_combo(left, 14, "Preset OLED/TFT z biblioteki", "display_preset_wizard", list(display_preset_names()))
    _vent_names = list(ventilation_preset_names(service=wizard2_preset_service))
    if DEFAULT_VENT_LID_PRESET not in _vent_names:
        _vent_names.insert(0, DEFAULT_VENT_LID_PRESET)
    if DEFAULT_VENT_SIDE_PRESET not in _vent_names:
        _vent_names.insert(0, DEFAULT_VENT_SIDE_PRESET)
    vent_lid_combo = add_combo(left, 15, "Preset wentylacji LID", "vent_lid_preset_wizard", _vent_names)
    vent_side_combo = add_combo(left, 16, "Preset wentylacji ściany", "vent_side_preset_wizard", _vent_names)
    _decor_names = list(decorative_preset_names(service=wizard2_preset_service))
    if DEFAULT_DECOR_LID_PRESET not in _decor_names:
        _decor_names.insert(0, DEFAULT_DECOR_LID_PRESET)
    if DEFAULT_DECOR_SIDE_PRESET not in _decor_names:
        _decor_names.insert(0, DEFAULT_DECOR_SIDE_PRESET)
    decor_lid_combo = add_combo(left, 17, "Preset ozdobnika LID", "decor_lid_preset_wizard", _decor_names)
    decor_side_combo = add_combo(left, 18, "Preset ozdobnika ściany", "decor_side_preset_wizard", _decor_names)
    _theme_names = list(case_theme_kit_names(service=wizard2_preset_service))
    if DEFAULT_CASE_THEME_KIT not in _theme_names:
        _theme_names.insert(0, DEFAULT_CASE_THEME_KIT)

    def _wizard2_engine_option_changed(_event=None):
        try:
            update_summary()  # R9.10B: wcześniej nieistniejące refresh_summary()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    tech_combo.bind("<<ComboboxSelected>>", _wizard2_engine_option_changed, add="+")
    display_combo.bind("<<ComboboxSelected>>", _wizard2_engine_option_changed, add="+")
    vent_lid_combo.bind("<<ComboboxSelected>>", _wizard2_engine_option_changed, add="+")
    vent_side_combo.bind("<<ComboboxSelected>>", _wizard2_engine_option_changed, add="+")
    decor_lid_combo.bind("<<ComboboxSelected>>", _wizard2_engine_option_changed, add="+")
    decor_side_combo.bind("<<ComboboxSelected>>", _wizard2_engine_option_changed, add="+")

    # A39: graficzny katalog korzysta bezpośrednio z aktywnego PresetService.
    # Nie tworzymy miniaturek na dysku ani drugiej kopii geometrii — Canvas
    # rysuje tę samą definicję, którą później instancjonuje Kreator 2.0.
    def open_wizard2_preset_catalog(initial_category=None):
        existing = getattr(app, "_wizard2_preset_catalog_window", None)
        try:
            if existing is not None and existing.winfo_exists():
                existing.lift(); existing.focus_force()
                return existing
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        cat_win = tk.Toplevel(win)
        app._wizard2_preset_catalog_window = cat_win
        cat_win.title("Kreator 2.0 — graficzny katalog biblioteki")
        cat_win.geometry("1040x690")
        cat_win.minsize(860, 560)
        cat_win.transient(win)

        root_cat = ttk.Frame(cat_win, padding=10)
        root_cat.pack(fill="both", expand=True)
        root_cat.columnconfigure(1, weight=1)
        root_cat.rowconfigure(1, weight=1)

        top = ttk.Frame(root_cat)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        top.columnconfigure(3, weight=1)
        ttk.Label(top, text="Kategoria").grid(row=0, column=0, sticky="w")
        remembered_cat = str(initial_category or getattr(app, "_wizard2_catalog_category", CATEGORY_VENT) or CATEGORY_VENT)
        if remembered_cat not in CATALOG_CATEGORIES:
            remembered_cat = CATEGORY_VENT
        category_var = tk.StringVar(value=remembered_cat)
        category_cb = ttk.Combobox(top, textvariable=category_var, values=list(CATALOG_CATEGORIES), state="readonly", width=19)
        category_cb.grid(row=0, column=1, sticky="w", padx=(6, 14))
        ttk.Label(top, text="Filtr").grid(row=0, column=2, sticky="w")
        filter_var = tk.StringVar(value="")
        filter_entry = ttk.Entry(top, textvariable=filter_var)
        filter_entry.grid(row=0, column=3, sticky="ew", padx=(6, 0))

        left_cat = ttk.Frame(root_cat)
        left_cat.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
        left_cat.rowconfigure(0, weight=1)
        left_cat.columnconfigure(0, weight=1)
        listbox = tk.Listbox(left_cat, width=43, exportselection=False, activestyle="dotbox")
        listbox.grid(row=0, column=0, sticky="nsew")
        list_scroll = ttk.Scrollbar(left_cat, orient="vertical", command=listbox.yview)
        list_scroll.grid(row=0, column=1, sticky="ns")
        listbox.configure(yscrollcommand=list_scroll.set)

        right_cat = ttk.Frame(root_cat)
        right_cat.grid(row=1, column=1, sticky="nsew")
        right_cat.columnconfigure(0, weight=1)
        right_cat.rowconfigure(0, weight=1)
        preview = tk.Canvas(right_cat, background="#FFFFFF", highlightthickness=1, highlightbackground="#CBD5E1")
        preview.grid(row=0, column=0, sticky="nsew")
        info_var = tk.StringVar(value="")
        ttk.Label(right_cat, textvariable=info_var, justify="left", foreground="#334155", wraplength=680).grid(
            row=1, column=0, sticky="ew", pady=(6, 0)
        )

        status_var = tk.StringVar(value="Wybierz preset z listy.")
        ttk.Label(root_cat, textvariable=status_var, foreground="#0F766E").grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(7, 2)
        )
        actions = ttk.Frame(root_cat)
        actions.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(5, 0))

        current_names = []

        def _scene_to_canvas(scene, box, *, title=""):
            x1, y1, x2, y2 = box
            if title:
                preview.create_text(x1 + 8, y1 + 7, anchor="nw", text=title, fill="#334155", font=("Segoe UI", 9, "bold"))
                y1 += 20
            bounds = scene.get("bounds", (-1.0, -1.0, 1.0, 1.0))
            min_x, min_y, max_x, max_y = [float(v) for v in bounds]
            span_x = max(0.01, max_x - min_x); span_y = max(0.01, max_y - min_y)
            pad = 24.0
            avail_w = max(20.0, x2 - x1 - 2 * pad); avail_h = max(20.0, y2 - y1 - 2 * pad)
            scale = min(avail_w / span_x, avail_h / span_y)
            cx = (x1 + x2) / 2.0 - ((min_x + max_x) / 2.0) * scale
            cy = (y1 + y2) / 2.0 + ((min_y + max_y) / 2.0) * scale

            # Rzeczywista obwiednia sceny i osie 0/0 pomagają ocenić kotwicę presetu.
            bx1 = cx + min_x * scale; bx2 = cx + max_x * scale
            by1 = cy - max_y * scale; by2 = cy - min_y * scale
            preview.create_rectangle(bx1, by1, bx2, by2, outline="#CBD5E1", dash=(4, 3))
            if bx1 <= cx <= bx2:
                preview.create_line(cx, by1, cx, by2, fill="#E2E8F0", dash=(2, 3))
            if by1 <= cy <= by2:
                preview.create_line(bx1, cy, bx2, cy, fill="#E2E8F0", dash=(2, 3))

            mode_style = {
                "cut": ("#B91C1C", "#FEE2E2"),
                "raised": ("#1D4ED8", "#DBEAFE"),
                "recess": ("#B45309", "#FEF3C7"),
            }
            for primitive in scene.get("primitives", []):
                pts = primitive_outline_points(primitive)
                flat = []
                for px, py in pts:
                    flat.extend((cx + px * scale, cy - py * scale))
                if len(flat) < 6:
                    continue
                mode = str(primitive.get("feature_mode", "cut") or "cut").lower()
                outline, fill = mode_style.get(mode, ("#475569", "#F1F5F9"))
                preview.create_polygon(*flat, outline=outline, fill=fill, width=1)
            preview.create_text(
                x2 - 8, y2 - 7, anchor="se",
                text=f"{span_x:.1f} × {span_y:.1f} mm • {scene.get('members', 0)} el.",
                fill="#64748B", font=("Segoe UI", 8)
            )

        def _selected_name():
            sel = listbox.curselection()
            if not sel:
                return ""
            idx = int(sel[0])
            return current_names[idx] if 0 <= idx < len(current_names) else ""

        def _draw_selected(_event=None):
            name = _selected_name()
            preview.delete("all")
            if not name:
                info_var.set("")
                return
            app._wizard2_catalog_category = category_var.get()
            app._wizard2_catalog_name = name
            try:
                cw = max(540, int(preview.winfo_width())); ch = max(370, int(preview.winfo_height()))
                if category_var.get() == CATEGORY_THEME:
                    data = build_theme_preview(name, service=wizard2_preset_service)
                    roles = (("lid", "LID"), ("front", "FRONT"), ("back", "BACK"), ("side", "SIDE"))
                    gap = 8; half_w = (cw - gap) / 2.0; half_h = (ch - gap) / 2.0
                    for idx, (role, label) in enumerate(roles):
                        scene = data.get("scenes", {}).get(role)
                        if not scene:
                            continue
                        col = idx % 2; row = idx // 2
                        box = (col * (half_w + gap), row * (half_h + gap), col * (half_w + gap) + half_w, row * (half_h + gap) + half_h)
                        _scene_to_canvas(scene, box, title=f"{label}: {data.get('components', {}).get(role, '')}")
                    info_var.set(f"Motyw {name} • 4 role • razem {data.get('members', 0)} członów.  Czerwony=cut, niebieski=raised, bursztynowy=recess.")
                else:
                    scene = build_preset_preview(name, service=wizard2_preset_service)
                    _scene_to_canvas(scene, (0, 0, cw, ch))
                    modes = ", ".join(scene.get("modes", ())) or "—"
                    detail = f"{scene.get('category','')} / {scene.get('subcategory','')} • tryb: {modes} • człony: {scene.get('members',0)}"
                    if scene.get("design_theme"):
                        detail += f" • motyw: {scene.get('design_theme')}"
                    if scene.get("note"):
                        detail += f"\n{scene.get('note')}"
                    info_var.set(detail)
            except Exception as exc:
                preview.create_text(20, 20, anchor="nw", text=f"Nie można narysować presetu:\n{exc}", fill="#B91C1C")
                info_var.set(str(exc))

        def _refresh_list(*_args, select_name=None):
            nonlocal current_names
            category = category_var.get()
            all_names = list(catalog_names(category, service=wizard2_preset_service))
            needle_text = filter_var.get().strip().casefold()
            current_names = [n for n in all_names if not needle_text or needle_text in n.casefold()]
            listbox.delete(0, "end")
            for name in current_names:
                listbox.insert("end", name)
            wanted = select_name or str(getattr(app, "_wizard2_catalog_name", "") or "")
            idx = 0
            if wanted in current_names:
                idx = current_names.index(wanted)
            if current_names:
                listbox.selection_set(idx); listbox.activate(idx); listbox.see(idx)
            status_var.set(f"{category}: {len(current_names)} / {len(all_names)} pozycji")
            _update_action_states()
            _draw_selected()

        def _apply_catalog(target):
            name = _selected_name()
            if not name:
                return
            category = category_var.get()
            mapping = {
                (CATEGORY_DISPLAY, "display"): "display_preset_wizard",
                (CATEGORY_VENT, "vent_lid"): "vent_lid_preset_wizard",
                (CATEGORY_VENT, "vent_side"): "vent_side_preset_wizard",
                (CATEGORY_DECOR, "decor_lid"): "decor_lid_preset_wizard",
                (CATEGORY_DECOR, "decor_side"): "decor_side_preset_wizard",
                (CATEGORY_THEME, "theme"): "theme_kit_name_wizard",
            }
            key = mapping.get((category, target))
            if not key:
                return
            vars_[key].set(name)
            try:
                update_summary()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            status_var.set(f"Ustawiono: {name}")

        action_specs = [
            ("Użyj OLED/TFT", "display", CATEGORY_DISPLAY),
            ("Użyj went. LID", "vent_lid", CATEGORY_VENT),
            ("Użyj went. ściana", "vent_side", CATEGORY_VENT),
            ("Użyj ozd. LID", "decor_lid", CATEGORY_DECOR),
            ("Użyj ozd. ściana", "decor_side", CATEGORY_DECOR),
            ("Użyj zestawu", "theme", CATEGORY_THEME),
        ]
        action_buttons = []
        for text, target, allowed_category in action_specs:
            btn = ttk.Button(actions, text=text, command=lambda t=target: _apply_catalog(t))
            btn.pack(side="left", padx=(0, 5))
            action_buttons.append((btn, allowed_category))
        ttk.Button(actions, text="Zamknij", command=cat_win.destroy).pack(side="right")

        def _update_action_states():
            category = category_var.get()
            for btn, allowed in action_buttons:
                btn.configure(state="normal" if category == allowed else "disabled")

        def _category_changed(_event=None):
            app._wizard2_catalog_category = category_var.get()
            filter_var.set("")
            preferred = {
                CATEGORY_DISPLAY: vars_["display_preset_wizard"].get(),
                CATEGORY_VENT: vars_["vent_lid_preset_wizard"].get(),
                CATEGORY_DECOR: vars_["decor_lid_preset_wizard"].get(),
                CATEGORY_THEME: vars_["theme_kit_name_wizard"].get(),
            }.get(category_var.get(), "")
            _refresh_list(select_name=preferred)

        def _double_click(_event=None):
            primary = {
                CATEGORY_DISPLAY: "display",
                CATEGORY_VENT: "vent_lid",
                CATEGORY_DECOR: "decor_lid",
                CATEGORY_THEME: "theme",
            }.get(category_var.get())
            if primary:
                _apply_catalog(primary)

        category_cb.bind("<<ComboboxSelected>>", _category_changed)
        filter_var.trace_add("write", lambda *_: _refresh_list())
        listbox.bind("<<ListboxSelect>>", _draw_selected)
        listbox.bind("<Double-Button-1>", _double_click)
        preview.bind("<Configure>", lambda _e: _draw_selected())
        filter_entry.bind("<Escape>", lambda _e: filter_var.set(""))

        def _catalog_close():
            try:
                if getattr(app, "_wizard2_preset_catalog_window", None) is cat_win:
                    app._wizard2_preset_catalog_window = None
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            cat_win.destroy()
        cat_win.protocol("WM_DELETE_WINDOW", _catalog_close)

        preferred = {
            CATEGORY_DISPLAY: vars_["display_preset_wizard"].get(),
            CATEGORY_VENT: vars_["vent_lid_preset_wizard"].get(),
            CATEGORY_DECOR: vars_["decor_lid_preset_wizard"].get(),
            CATEGORY_THEME: vars_["theme_kit_name_wizard"].get(),
        }.get(category_var.get(), "")
        _refresh_list(select_name=preferred)
        return cat_win

    catalog_btn = ttk.Button(left, text="Graficzny katalog presetów…", command=open_wizard2_preset_catalog)
    catalog_btn.grid(row=19, column=0, columnspan=2, sticky="ew", pady=(7, 3))
    try:
        app.attach_field_tooltip(catalog_btn, "A39: podgląd rzeczywistej geometrii OLED/TFT, wentylacji, ozdobników i kompletnych zestawów motywu z aktywnej biblioteki CaseLab.")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    add_entry(right, 0, "Szerokość PCB X", "board_w")
    add_entry(right, 1, "Długość PCB Y", "board_l")
    add_entry(right, 2, "Grubość PCB", "board_th")
    add_entry(right, 3, "Wysokość elementów na PCB", "board_h")
    add_entry(right, 4, "Margines boczny PCB", "side_margin")
    add_entry(right, 5, "Zapas nad PCB/elementami", "top_margin")
    add_entry(right, 6, "Grubość podstawy / bottom", "bottom_margin")
    add_entry(right, 7, "Elementy pod PCB", "pcb_under_h")
    add_check(right, 8, "LiPo płaski pod PCB", "battery_lipo_enabled_wizard")
    add_entry(right, 9, "LiPo X wymiar", "battery_lipo_w_wizard")
    add_entry(right, 10, "LiPo Y wymiar", "battery_lipo_l_wizard")
    add_entry(right, 11, "LiPo grubość Z", "battery_lipo_h_wizard")
    add_entry(right, 12, "Luz nad LiPo", "battery_lipo_clearance_wizard")
    add_entry(right, 13, "LiPo pozycja X", "battery_lipo_x_wizard")
    add_entry(right, 14, "LiPo pozycja Y", "battery_lipo_y_wizard")
    add_check(right, 15, "Auto powiększ przestrzeń pod PCB", "battery_lipo_auto_raise_pcb_wizard")
    add_check(right, 16, "Ramka/uchwyt LiPo na dnie", "battery_lipo_tray_enabled_wizard")
    add_entry(right, 17, "Ramka LiPo ścianka", "battery_lipo_tray_wall_wizard")
    add_entry(right, 18, "Ramka LiPo wysokość", "battery_lipo_tray_h_wizard")
    add_entry(right, 19, "Ramka LiPo luz", "battery_lipo_tray_gap_wizard")
    add_check(right, 20, "Ramka LiPo stopery", "battery_lipo_tray_end_stops_wizard")
    add_check(right, 21, "Kanał przewodów LiPo", "battery_lipo_wire_channel_wizard")
    add_entry(right, 22, "Kanał strona", "battery_lipo_wire_channel_side_wizard")
    add_entry(right, 23, "Kanał W", "battery_lipo_wire_channel_w_wizard")
    add_check(right, 24, "Wnęka/kieszeń LiPo od spodu", "battery_lipo_pocket_enabled_wizard")
    add_entry(right, 25, "Wnęka ścianka", "battery_lipo_pocket_wall_wizard")
    add_entry(right, 26, "Wnęka wysokość", "battery_lipo_pocket_h_wizard")
    add_entry(right, 27, "Wnęka luz", "battery_lipo_pocket_gap_wizard")
    add_check(right, 28, "Wnęka otwory przewodów", "battery_lipo_pocket_wire_holes_wizard")
    add_entry(right, 29, "Wnęka strona przewodów", "battery_lipo_pocket_wire_hole_side_wizard")
    add_entry(right, 30, "Wnęka otwór przewodu D", "battery_lipo_pocket_wire_hole_d_wizard")
    add_entry(right, 31, "Wnęka rozstaw otworów", "battery_lipo_pocket_wire_hole_spacing_wizard")
    add_check(right, 32, "Klapka serwisowa LiPo", "battery_lipo_hatch_enabled_wizard")
    add_check(right, 33, "Klapka na śruby", "battery_lipo_hatch_screw_enabled_wizard")
    add_check(right, 34, "Auto słupki wsuwanej PCB", "slide_posts_auto")
    # R9.3A6: każdy parametr prawej kolumny ma własny wiersz grid.
    # Wcześniej wiersze 49..53 były wielokrotnie używane przez kilka grup,
    # przez co kontrolki nakładały się na siebie i część opcji była nieczytelna.
    add_check(right, 35, "Auto offset PCB ze złączy", "connector_offset_auto")
    add_entry(right, 36, "DB9/front wystaje poza PCB", "front_connector_overhang")
    add_entry(right, 37, "USB/back wystaje poza PCB", "back_connector_overhang")
    add_entry(right, 38, "Luz DB9 do FRONT", "front_connector_target_gap")
    add_entry(right, 39, "Luz USB do BACK", "back_connector_target_gap")
    add_entry(right, 40, "PCB Y offset", "pcb_y_offset")
    add_check(right, 41, "Cienki panel BACK przy PCB", "thin_back_panel")
    add_entry(right, 42, "Grubość cienkiego panelu", "thin_back_panel_th")
    add_check(right, 43, "FRONT blisko PCB / wolny środek", "front_panel_near_pcb")
    add_entry(right, 44, "Wolny środek FRONT W", "front_panel_center_relief_w")
    add_check(right, 45, "BACK blisko PCB / wolny środek", "back_panel_near_pcb")
    add_entry(right, 46, "Wolny środek BACK W", "back_panel_center_relief_w")
    add_entry(right, 47, "Luz montażowy panelu", "panel_clearance_wizard")
    add_entry(right, 48, "Wypustki liczba 0/2/4", "panel_press_tab_count_wizard")
    add_entry(right, 49, "Wypustka W", "panel_press_tab_w_wizard")
    add_entry(right, 50, "Wypustka H", "panel_press_tab_h_wizard")
    add_entry(right, 51, "Wypustka głębokość", "panel_press_tab_depth_wizard")
    add_entry(right, 52, "Luz gniazda wypustki panelu", "panel_press_tab_clearance_wizard")
    add_entry(right, 53, "Ścianka wspólna", "wall")
    add_check(right, 54, "Osobne ścianki FRONT/BACK/LEFT/RIGHT", "wall_individual")
    add_entry(right, 55, "Ścianka FRONT", "wall_front_wizard")
    add_entry(right, 56, "Ścianka BACK", "wall_back_wizard")
    add_entry(right, 57, "Ścianka LEFT", "wall_left_wizard")
    add_entry(right, 58, "Ścianka RIGHT", "wall_right_wizard")
    add_entry(right, 59, "Promień narożników", "corner_r")
    add_entry(right, 60, "Wysokość słupków PCB", "post_h")
    add_entry(right, 61, "Średnica słupków PCB", "post_d")
    add_entry(right, 62, "Odsunięcie słupków", "post_offset")
    add_entry(right, 63, "Wsunięcie rantu pokrywki", "lid_rim_inset_wizard")
    add_combo(right, 64, "Materiał", "material", ["PLA", "PETG", "ABS/ASA"])
    add_check(right, 65, "Auto słupki z otworem pod PCB", "hole_posts_auto")
    add_entry(right, 66, "Margines słupków od krawędzi PCB", "pcb_post_edge_margin")

    features.columnconfigure(0, weight=1)
    features.columnconfigure(1, weight=1)
    feature_items = [
        ("usb_c", "USB-C na przedniej ścianie"),
        ("micro_usb", "Micro USB / serwis"),
        ("power", "Otwór zasilania DC"),
        ("ethernet", "RJ45 / Ethernet"),
        ("db9", "DB9 PCB 17.8x9.2 / śruby 25"),
        ("cable", "Przepust przewodu"),
        ("led", "LED 5 mm na pokrywce"),
        ("lightpipe", "Light-pipe — biblioteka CaseLab"),
        ("button", "Przycisk 6 mm na pokrywce"),
        ("switch_rect", "Przełącznik prostokątny"),
        ("oled", "Okno OLED/TFT w pokrywce"),
        ("vent_lid", "Wentylacja biblioteczna LID"),
        ("vent_side", "Wentylacja biblioteczna ściany"),
        ("decor_lid", "Ozdobnik biblioteczny LID"),
        ("decor_side", "Ozdobnik biblioteczny ściany"),
        ("sensor_holes", "Otwory czujnika / dźwięku"),
        ("front_panel", "Panel front jako osobny moduł"),
        ("back_panel", "Panel tylny jako osobny moduł"),
        ("dividers", "Przegrody wewnętrzne"),
        ("mounting_holes", "Otwory montażowe w dnie"),
        ("text_label", "Napis z nazwą na pokrywce"),
        ("io_labels", "Opisy I/O przy złączach"),
    ]
    for idx, (key, text) in enumerate(feature_items):
        cell = ttk.Frame(features)
        cell.grid(row=idx // 2, column=idx % 2, sticky="ew", padx=(0, 10), pady=1)
        cell.columnconfigure(0, weight=1)
        cb = ttk.Checkbutton(cell, text=text, variable=vars_[key], command=lambda: update_summary())
        cb.grid(row=0, column=0, sticky="w")
        attach_wizard_tip(cb, key)
        count_key = f"{key}_count"
        if count_key in vars_:
            ttk.Label(cell, text="×").grid(row=0, column=1, sticky="e", padx=(4, 1))
            cnt = ttk.Entry(cell, textvariable=vars_[count_key], width=3, justify="center")
            cnt.grid(row=0, column=2, sticky="e")
            attach_wizard_tip(cnt, "start_count")
            cnt.bind("<KeyRelease>", lambda event=None: update_summary())
            cnt.bind("<FocusOut>", lambda event=None: update_summary())

    # A47A: w Kreatorze użytkownik widzi tę samą prostą hierarchię co w
    # głównej zakładce: PRESET obudowy -> MOTYW -> STYL. Wewnętrznie nadal
    # zapisujemy kompatybilne pola A47 theme + variant.
    theme_row_index = (len(feature_items) + 1) // 2
    universal_frame = ttk.LabelFrame(features, text="Styl obudowy — PRESET / MOTYW / STYL", padding=6)
    universal_frame.grid(row=theme_row_index, column=0, columnspan=2, sticky="ew", pady=(8, 0))
    universal_frame.columnconfigure(1, weight=1)

    universal_enable = ttk.Checkbutton(
        universal_frame, text="Zastosuj wybrany styl do nowej obudowy",
        variable=vars_["universal_theme_enabled_wizard"], command=lambda: update_summary(),
    )
    universal_enable.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 3))
    attach_wizard_tip(universal_enable, "universal_theme_enabled_wizard")

    try:
        _simple_initial = enclosure_selector_from_theme(
            vars_["universal_theme_name_wizard"].get(), vars_["universal_theme_variant_wizard"].get()
        )
    except Exception:
        _simple_initial = {}
    _simple_preset_names = list(enclosure_selector_preset_names())
    _simple_preset_default = str(_simple_initial.get("preset") or (_simple_preset_names[0] if _simple_preset_names else ""))
    _simple_motif_default = str(_simple_initial.get("motif") or enclosure_selector_default_motif(_simple_preset_default))
    _simple_style_default = str(_simple_initial.get("style") or enclosure_selector_default_style(_simple_preset_default, _simple_motif_default))
    _simple_preset_var = tk.StringVar(value=_simple_preset_default)
    _simple_motif_var = tk.StringVar(value=_simple_motif_default)
    _simple_style_var = tk.StringVar(value=_simple_style_default)

    ttk.Label(universal_frame, text="1. Wybierz preset", font=("Segoe UI", 9, "bold")).grid(row=1, column=0, sticky="w", padx=(0, 6), pady=(2, 1))
    _simple_preset_combo = ttk.Combobox(
        universal_frame, textvariable=_simple_preset_var, values=_simple_preset_names, state="readonly", width=30
    )
    _simple_preset_combo.grid(row=1, column=1, sticky="ew", pady=(2, 1))
    _simple_preset_desc = ttk.Label(universal_frame, text="", foreground="#555555", wraplength=760, justify="left")
    _simple_preset_desc.grid(row=2, column=0, columnspan=2, sticky="ew", padx=(18, 0), pady=(0, 4))

    ttk.Label(universal_frame, text="2. Wybierz motyw", font=("Segoe UI", 9, "bold")).grid(row=3, column=0, sticky="w", padx=(0, 6), pady=(2, 1))
    _simple_motif_combo = ttk.Combobox(universal_frame, textvariable=_simple_motif_var, values=[], state="readonly", width=30)
    _simple_motif_combo.grid(row=3, column=1, sticky="ew", pady=(2, 1))
    _simple_motif_desc = ttk.Label(universal_frame, text="", foreground="#555555", wraplength=760, justify="left")
    _simple_motif_desc.grid(row=4, column=0, columnspan=2, sticky="ew", padx=(18, 0), pady=(0, 4))

    ttk.Label(universal_frame, text="3. Wybierz styl", font=("Segoe UI", 9, "bold")).grid(row=5, column=0, sticky="w", padx=(0, 6), pady=(2, 1))
    _simple_style_combo = ttk.Combobox(universal_frame, textvariable=_simple_style_var, values=[], state="readonly", width=30)
    _simple_style_combo.grid(row=5, column=1, sticky="ew", pady=(2, 1))
    _simple_style_desc = ttk.Label(universal_frame, text="", foreground="#555555", wraplength=760, justify="left")
    _simple_style_desc.grid(row=6, column=0, columnspan=2, sticky="ew", padx=(18, 0), pady=(0, 4))

    _universal_wall_keys = (
        ("LID", "universal_theme_lid_wizard"),
        ("FRONT", "universal_theme_front_wizard"),
        ("BACK", "universal_theme_back_wizard"),
        ("LEFT", "universal_theme_left_wizard"),
        ("RIGHT", "universal_theme_right_wizard"),
        ("BOTTOM", "universal_theme_bottom_wizard"),
    )

    def _sync_simple_selector_to_a47(*, reset_surfaces=False):
        resolved = enclosure_selector_resolve(_simple_preset_var.get(), _simple_motif_var.get(), _simple_style_var.get())
        if not resolved:
            return
        vars_["universal_theme_name_wizard"].set(resolved["theme"])
        vars_["universal_theme_variant_wizard"].set(resolved["variant"])
        # Zmiana samego stylu nie kasuje ręcznie wybranego zakresu ścian.
        # Domyślny zakres wczytujemy tylko po zmianie PRESETU obudowy.
        if reset_surfaces:
            selected = set(resolved.get("surfaces", []) or [])
            for wall_label, key in _universal_wall_keys:
                wall = wall_label.lower()
                vars_[key].set(wall in selected)

    def _refresh_simple_style(event=None, *, reset_surfaces=False):
        preset = _simple_preset_var.get()
        motif = _simple_motif_var.get()
        styles = list(enclosure_selector_style_names(preset, motif))
        _simple_style_combo.configure(values=styles)
        if _simple_style_var.get() not in styles:
            _simple_style_var.set(enclosure_selector_default_style(preset, motif))
        _simple_preset_desc.configure(text=enclosure_selector_preset_description(preset))
        _simple_motif_desc.configure(text=enclosure_selector_motif_description(preset, motif))
        _simple_style_desc.configure(text=enclosure_selector_style_description(preset, motif, _simple_style_var.get()))
        _sync_simple_selector_to_a47(reset_surfaces=reset_surfaces)
        update_summary()

    def _refresh_simple_motif(event=None, *, reset_surfaces=False):
        preset = _simple_preset_var.get()
        motifs = list(enclosure_selector_motif_names(preset))
        _simple_motif_combo.configure(values=motifs)
        if _simple_motif_var.get() not in motifs:
            _simple_motif_var.set(enclosure_selector_default_motif(preset))
        _refresh_simple_style(reset_surfaces=reset_surfaces)

    _simple_preset_combo.bind("<<ComboboxSelected>>", lambda _e: _refresh_simple_motif(reset_surfaces=True), add="+")
    _simple_motif_combo.bind("<<ComboboxSelected>>", lambda _e: _refresh_simple_style(reset_surfaces=False), add="+")
    _simple_style_combo.bind("<<ComboboxSelected>>", lambda _e: _refresh_simple_style(reset_surfaces=False), add="+")

    # Zakres ścian jest zaawansowany: domyślnie bierzemy powierzchnie zalecane
    # przez preset, ale użytkownik nadal może je ręcznie zmienić.
    _range_shell = ttk.Frame(universal_frame)
    _range_shell.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(3, 0))
    _range_visible = tk.BooleanVar(value=False)
    _range_frame = ttk.Frame(_range_shell)

    def _toggle_range():
        if _range_visible.get():
            _range_frame.grid_remove()
            _range_visible.set(False)
            _range_btn.configure(text="▶ Zakres powierzchni")
        else:
            _range_frame.grid(row=1, column=0, sticky="ew", pady=(3, 0))
            _range_visible.set(True)
            _range_btn.configure(text="▼ Zakres powierzchni")

    _range_btn = ttk.Button(_range_shell, text="▶ Zakres powierzchni", command=_toggle_range)
    _range_btn.grid(row=0, column=0, sticky="w")
    ttk.Label(_range_frame, text="Powierzchnie:").pack(side="left", padx=(0, 5))
    for _label, _key in _universal_wall_keys:
        ttk.Checkbutton(_range_frame, text=_label, variable=vars_[_key], command=lambda: update_summary()).pack(side="left", padx=(0, 5))

    # A50: ustawienia ruchomego ekranu w tym samym miejscu co PRESET/MOTYW/STYL.
    # Sekcja jest domyślnie zwinięta i nie komplikuje zwykłych motywów WOOD/RIVETED.
    _tilt_shell = ttk.Frame(universal_frame)
    _tilt_shell.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(4, 0))
    _tilt_visible = tk.BooleanVar(value=False)
    # Compatibility contract: "LID z ruchomym TFT — A50H8 FLUSH" remains available as the FLUSH option.
    _tilt_frame = ttk.LabelFrame(_tilt_shell, text="LID z ruchomym TFT — A50H9 DUAL", padding=6)
    _tilt_frame.columnconfigure(1, weight=1); _tilt_frame.columnconfigure(3, weight=1)

    def _toggle_tilt_a50():
        if _tilt_visible.get():
            _tilt_frame.grid_remove(); _tilt_visible.set(False)
            _tilt_btn.configure(text="▶ LID z ruchomym TFT (opcjonalnie)")
        else:
            _tilt_frame.grid(row=1, column=0, sticky="ew", pady=(3, 0)); _tilt_visible.set(True)
            _tilt_btn.configure(text="▼ LID z ruchomym TFT (opcjonalnie)")

    _tilt_btn = ttk.Button(_tilt_shell, text="▶ LID z ruchomym TFT (opcjonalnie)", command=_toggle_tilt_a50)
    _tilt_btn.grid(row=0, column=0, sticky="w")
    ttk.Checkbutton(_tilt_frame, text="Generuj NOWY LID z integralnym zawiasem", variable=vars_["tilting_display_enabled_wizard"], command=lambda: update_summary()).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0,3))
    ttk.Checkbutton(_tilt_frame, text="Sprawdź dopasowanie do LID", variable=vars_["tilting_display_auto_fit_wizard"], command=lambda: update_summary()).grid(row=0, column=2, columnspan=2, sticky="w", pady=(0,3))
    ttk.Label(_tilt_frame, text="Tryb").grid(row=1, column=0, sticky="w", padx=(0,4), pady=2)
    ttk.Combobox(_tilt_frame, textvariable=vars_["tilting_display_mode_wizard"], values=["WYŁĄCZONY","ZAMKNIĘTY","PODNIESIONY"], state="readonly", width=14).grid(row=1,column=1,sticky="ew",pady=2)
    ttk.Label(_tilt_frame, text="Kąt [°]").grid(row=1,column=2,sticky="w",padx=(8,4),pady=2)
    ttk.Entry(_tilt_frame, textvariable=vars_["tilting_display_angle_wizard"], width=8).grid(row=1,column=3,sticky="ew",pady=2)
    ttk.Label(_tilt_frame, text="Pozycja").grid(row=2,column=0,sticky="w",padx=(0,4),pady=2)
    ttk.Combobox(_tilt_frame, textvariable=vars_["tilting_display_position_wizard"], values=["AUTO","UPPER_LEFT","UPPER_CENTER"], state="readonly", width=14).grid(row=2,column=1,sticky="ew",pady=2)
    ttk.Label(_tilt_frame, text="Wymiary TFT").grid(row=2,column=2,sticky="w",padx=(8,4),pady=2)
    ttk.Label(_tilt_frame, text="z wybranego presetu OLED/TFT", foreground="#555555", wraplength=180, justify="left").grid(row=2,column=3,sticky="ew",pady=2)
    ttk.Label(_tilt_frame,text="Margines auto / grubość").grid(row=3,column=0,sticky="w",padx=(0,4),pady=2)
    _tilt_pg=ttk.Frame(_tilt_frame); _tilt_pg.grid(row=3,column=1,sticky="ew"); _tilt_pg.columnconfigure(0,weight=1); _tilt_pg.columnconfigure(2,weight=1)
    ttk.Entry(_tilt_pg,textvariable=vars_["tilting_display_panel_margin_wizard"],width=6).grid(row=0,column=0,sticky="ew"); ttk.Label(_tilt_pg,text="/").grid(row=0,column=1,padx=2); ttk.Entry(_tilt_pg,textvariable=vars_["tilting_display_panel_thickness_wizard"],width=6).grid(row=0,column=2,sticky="ew")
    ttk.Label(_tilt_frame,text="Oś Ø / luz").grid(row=3,column=2,sticky="w",padx=(8,4),pady=2)
    _tilt_hinge=ttk.Frame(_tilt_frame); _tilt_hinge.grid(row=3,column=3,sticky="ew"); _tilt_hinge.columnconfigure(0,weight=1); _tilt_hinge.columnconfigure(2,weight=1)
    ttk.Entry(_tilt_hinge,textvariable=vars_["tilting_display_hinge_pin_d_wizard"],width=6).grid(row=0,column=0,sticky="ew"); ttk.Label(_tilt_hinge,text="/").grid(row=0,column=1,padx=2); ttk.Entry(_tilt_hinge,textvariable=vars_["tilting_display_hinge_clearance_wizard"],width=6).grid(row=0,column=2,sticky="ew")
    ttk.Label(_tilt_frame,text="Wspornik zawiasu").grid(row=4,column=0,sticky="w",padx=(0,4),pady=2)
    ttk.Entry(_tilt_frame,textvariable=vars_["tilting_display_support_width_wizard"],width=8).grid(row=4,column=1,sticky="ew",pady=2)
    ttk.Checkbutton(_tilt_frame,text="Blokada ramki TFT 45° — 2 strony (FDM)",variable=vars_["tilting_display_lock_notch_wizard"],command=lambda: update_summary()).grid(row=4,column=2,columnspan=2,sticky="w",padx=(8,0),pady=2)
    ttk.Label(_tilt_frame,text="Mocowanie TFT").grid(row=5,column=0,sticky="w",padx=(0,4),pady=2)
    ttk.Combobox(_tilt_frame,textvariable=vars_["tilting_display_mount_mode_wizard"],values=["AUTO","ŚRUBY Z PROJEKTU","RAMKA DOCISKOWA"],state="readonly",width=18).grid(row=5,column=1,sticky="ew",pady=2)
    ttk.Label(_tilt_frame,text="Docisk gr. / śruba Ø").grid(row=5,column=2,sticky="w",padx=(8,4),pady=2)
    _tilt_ret=ttk.Frame(_tilt_frame); _tilt_ret.grid(row=5,column=3,sticky="ew"); _tilt_ret.columnconfigure(0,weight=1); _tilt_ret.columnconfigure(2,weight=1)
    ttk.Entry(_tilt_ret,textvariable=vars_["tilting_display_retainer_thickness_wizard"],width=6).grid(row=0,column=0,sticky="ew"); ttk.Label(_tilt_ret,text="/").grid(row=0,column=1,padx=2); ttk.Entry(_tilt_ret,textvariable=vars_["tilting_display_retainer_screw_d_wizard"],width=6).grid(row=0,column=2,sticky="ew")
    ttk.Label(_tilt_frame,text="Luz kieszeni / prowadnik").grid(row=6,column=0,sticky="w",padx=(0,4),pady=2)
    _tilt_fit=ttk.Frame(_tilt_frame); _tilt_fit.grid(row=6,column=1,sticky="ew"); _tilt_fit.columnconfigure(0,weight=1); _tilt_fit.columnconfigure(2,weight=1)
    ttk.Entry(_tilt_fit,textvariable=vars_["tilting_display_pcb_clearance_wizard"],width=6).grid(row=0,column=0,sticky="ew"); ttk.Label(_tilt_fit,text="/").grid(row=0,column=1,padx=2); ttk.Entry(_tilt_fit,textvariable=vars_["tilting_display_locator_clearance_wizard"],width=6).grid(row=0,column=2,sticky="ew")
    _tilt_flags=ttk.Frame(_tilt_frame); _tilt_flags.grid(row=6,column=2,columnspan=2,sticky="w",padx=(8,0))
    ttk.Checkbutton(_tilt_flags,text="Pozycjonery PCB",variable=vars_["tilting_display_locator_enabled_wizard"],command=lambda: update_summary()).pack(side="left",padx=(0,8))
    ttk.Checkbutton(_tilt_flags,text="Odciążenie przewodu S",variable=vars_["tilting_display_strain_relief_enabled_wizard"],command=lambda: update_summary()).pack(side="left")
    ttk.Label(_tilt_frame,text="Konstrukcja klapki").grid(row=7,column=0,sticky="w",padx=(0,4),pady=2)
    ttk.Combobox(
        _tilt_frame, textvariable=vars_["tilting_display_lid_integration_mode_wizard"],
        values=["KLASYCZNY / NA POKRYWCE","ZLICOWANY Z LID"], state="readonly", width=24,
    ).grid(row=7,column=1,columnspan=3,sticky="ew",pady=2)
    ttk.Label(_tilt_frame,text="Szczelina klapka ↔ LID [mm]").grid(row=8,column=0,sticky="w",padx=(0,4),pady=2)
    ttk.Entry(_tilt_frame,textvariable=vars_["tilting_display_lid_flush_gap_wizard"],width=8).grid(row=8,column=1,sticky="ew",pady=2)
    ttk.Label(_tilt_frame,text="Dotyczy trybu ZLICOWANY Z LID",foreground="#555555").grid(row=8,column=2,columnspan=2,sticky="w",padx=(8,0),pady=2)
    ttk.Label(_tilt_frame,text="A50H9: KLASYCZNY zachowuje klapkę nad pokrywką jak A50G–H7; ZLICOWANY wprowadza klapkę w wycięcie LID jak A50H8.",foreground="#555555",wraplength=520,justify="left").grid(row=9,column=0,columnspan=4,sticky="ew",pady=(4,0))

    # Przy otwieraniu istniejącego projektu zachowujemy jego własny zakres ścian.
    # Inicjalizację selektora wykonujemy dopiero po zdefiniowaniu update_summary().
    # Wcześniejsze wywołanie tutaj kończyło się NameError podczas otwierania Kreatora 2.0.

    # A38: dotychczasowe 'motywy' biblioteczne są w praktyce zestawami
    # dekoracji lokalnych. Zachowujemy ich pełną funkcjonalność i pozycje,
    # ale nazywamy je zgodnie z rolą, żeby nie konkurowały z A47.
    decor_extra_visible = tk.BooleanVar(value=False)
    decor_extra_toggle = ttk.Button(features, text="▶ Dodatkowe ozdobniki (opcjonalne)")
    decor_extra_toggle.grid(row=theme_row_index + 1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
    decor_kit_frame = ttk.LabelFrame(features, text="Dodatkowe ozdobniki — biblioteka CaseLab", padding=6)
    decor_kit_frame.grid(row=theme_row_index + 2, column=0, columnspan=2, sticky="ew", pady=(4, 0))
    decor_kit_frame.grid_remove()

    def _toggle_decor_extra():
        if decor_extra_visible.get():
            decor_kit_frame.grid_remove()
            decor_extra_visible.set(False)
            decor_extra_toggle.configure(text="▶ Dodatkowe ozdobniki (opcjonalne)")
        else:
            decor_kit_frame.grid()
            decor_extra_visible.set(True)
            decor_extra_toggle.configure(text="▼ Dodatkowe ozdobniki (opcjonalne)")

    decor_extra_toggle.configure(command=_toggle_decor_extra)
    decor_kit_frame.columnconfigure(1, weight=1)
    ttk.Label(decor_kit_frame, text="Zestaw dekoracyjny").grid(row=0, column=0, sticky="w", padx=(0, 6))
    theme_inline_combo = ttk.Combobox(
        decor_kit_frame, textvariable=vars_["theme_kit_name_wizard"], values=_theme_names, state="readonly", width=24
    )
    theme_inline_combo.grid(row=0, column=1, sticky="ew", padx=(0, 8))
    theme_inline_combo.bind("<<ComboboxSelected>>", _wizard2_engine_option_changed, add="+")

    checks = ttk.Frame(decor_kit_frame)
    checks.grid(row=0, column=2, sticky="e")
    for _label, _key in (("LID", "theme_lid"), ("FRONT", "theme_front"), ("BACK", "theme_back"), ("LEFT", "theme_left"), ("RIGHT", "theme_right")):
        ttk.Checkbutton(checks, text=_label, variable=vars_[_key], command=lambda: update_summary()).pack(side="left", padx=(0, 4))

    def _theme_all(value=True):
        for _key in ("theme_lid", "theme_front", "theme_back", "theme_left", "theme_right"):
            vars_[_key].set(bool(value))
        update_summary()

    ttk.Button(decor_kit_frame, text="Całość", width=7, command=lambda: _theme_all(True)).grid(row=0, column=3, padx=(4, 2))
    ttk.Button(decor_kit_frame, text="Wyłącz", width=7, command=lambda: _theme_all(False)).grid(row=0, column=4, padx=(2, 0))
    ttk.Label(
        decor_kit_frame, text="Lokalne, przesuwalne presety LID/FRONT/BACK/SIDE — nie zmieniają wybranego typu obudowy.",
        foreground="#555555", wraplength=520, justify="left",
    ).grid(row=1, column=0, columnspan=5, sticky="w", pady=(4, 0))

    # A46 RIVETED pozostaje w danych formularza jako ścieżka migracyjna dla
    # starszych projektów, ale nie ma już drugiego, konkurującego panelu UI.
    # Historyczna nazwa panelu dla regresji/migracji: RIVETED CRATE — gotowy profil A44

    # FIX250E: parametry położenia elementów startowych.
    # Pola są widoczne od razu, ale używane tylko dla zaznaczonych elementów.
    placement = ttk.LabelFrame(features, text="Pozycje elementów startowych", padding=6)
    placement.grid(row=theme_row_index + 3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
    for c in range(6):
        placement.columnconfigure(c, weight=1 if c in (1, 3, 5) else 0)

    # FIX250I: elementy startowe mogą być dodawane nie tylko na ściany obudowy,
    # ale również bezpośrednio na panele wsuwane / wyjmowane.
    wall_values = ["front", "back", "left", "right", "lid", "bottom", "panel_front", "panel_back"]

    def add_pos_pair(row, col, label, wall_key, key_a, key_b, tip_key, label_a="X/Y", label_b="Z/Y"):
        lbl = ttk.Label(placement, text=label)
        lbl.grid(row=row, column=col, sticky="w", padx=(0, 4), pady=2)
        attach_wizard_tip(lbl, tip_key)
        box = ttk.Frame(placement)
        box.grid(row=row, column=col + 1, sticky="ew", padx=(0, 8), pady=2)
        wall_cb = ttk.Combobox(box, textvariable=vars_[wall_key], values=wall_values, state="readonly", width=11)
        wall_cb.pack(side="left", padx=(0, 4))
        ttk.Label(box, text=label_a).pack(side="left")
        e1 = ttk.Entry(box, textvariable=vars_[key_a], width=6, justify="right")
        e1.pack(side="left", padx=(2, 4))
        ttk.Label(box, text=label_b).pack(side="left")
        e2 = ttk.Entry(box, textvariable=vars_[key_b], width=6, justify="right")
        e2.pack(side="left", padx=(2, 0))
        attach_wizard_tip(wall_cb, tip_key)
        attach_wizard_tip(e1, tip_key)
        attach_wizard_tip(e2, tip_key)
        return wall_cb, e1, e2

    add_pos_pair(0, 0, "USB-C", "usb_c_wall", "usb_c_x", "usb_c_z", "usb_c_pos")
    add_pos_pair(0, 2, "Micro", "micro_usb_wall", "micro_usb_x", "micro_usb_z", "micro_usb_pos")
    add_pos_pair(0, 4, "Przeł.", "switch_wall", "switch_x", "switch_z", "switch_pos")
    add_pos_pair(1, 0, "DC", "power_wall", "power_x", "power_z", "power_pos")
    add_pos_pair(1, 2, "RJ45", "ethernet_wall", "ethernet_x", "ethernet_z", "ethernet_pos")
    add_pos_pair(1, 4, "DB9", "db9_wall", "db9_x", "db9_z", "db9_pos")
    add_pos_pair(2, 0, "Przewód", "cable_wall", "cable_x", "cable_z", "cable_pos")
    add_pos_pair(2, 2, "LED", "led_wall", "led_x", "led_y", "lid_pos")
    add_pos_pair(2, 4, "Przycisk", "button_wall", "button_x", "button_y", "lid_pos")
    add_pos_pair(3, 0, "OLED", "oled_wall", "oled_x", "oled_y", "lid_pos")
    add_pos_pair(3, 2, "Light-pipe", "lightpipe_wall", "lightpipe_x", "lightpipe_y", "lightpipe_pos")

    vent_side_wall_cb, _vent_side_u_entry, _vent_side_v_entry = add_pos_pair(3, 4, "Went. śc.", "vent_side_wall", "vent_side_x", "vent_side_z", "vent_side")
    vent_side_wall_cb.configure(values=["front", "back", "left", "right", "panel_front", "panel_back"])
    decor_side_wall_cb, _decor_side_u_entry, _decor_side_v_entry = add_pos_pair(4, 4, "Ozd. śc.", "decor_side_wall", "decor_side_x", "decor_side_z", "decor_side")
    decor_side_wall_cb.configure(values=["front", "back", "left", "right", "panel_front", "panel_back"])
    # Wentylacja LID ma stałą powierzchnię LID, ale własne X/Y jak pozostałe
    # elementy pokrywki. Pole wall pozostaje w stanie edycji dla jednolitego
    # round-tripu i nie jest eksponowane jako wybór użytkownika.
    vent_lid_row = ttk.Frame(placement)
    vent_lid_row.grid(row=4, column=0, columnspan=3, sticky="ew", pady=2)
    ttk.Label(vent_lid_row, text="Went. LID").pack(side="left")
    ttk.Label(vent_lid_row, text="X").pack(side="left", padx=(8, 2))
    ttk.Entry(vent_lid_row, textvariable=vars_["vent_lid_x"], width=6, justify="right").pack(side="left")
    ttk.Label(vent_lid_row, text="Y").pack(side="left", padx=(6, 2))
    ttk.Entry(vent_lid_row, textvariable=vars_["vent_lid_y"], width=6, justify="right").pack(side="left")

    decor_lid_row = ttk.Frame(placement)
    decor_lid_row.grid(row=5, column=0, columnspan=3, sticky="ew", pady=2)
    ttk.Label(decor_lid_row, text="Ozd. LID").pack(side="left")
    ttk.Label(decor_lid_row, text="X").pack(side="left", padx=(8, 2))
    ttk.Entry(decor_lid_row, textvariable=vars_["decor_lid_x"], width=6, justify="right").pack(side="left")
    ttk.Label(decor_lid_row, text="Y").pack(side="left", padx=(6, 2))
    ttk.Entry(decor_lid_row, textvariable=vars_["decor_lid_y"], width=6, justify="right").pack(side="left")

    text_row = ttk.Frame(placement)
    text_row.grid(row=6, column=0, columnspan=6, sticky="ew", pady=(4, 0))
    text_row.columnconfigure(1, weight=1)
    ttk.Label(text_row, text="Treść napisu").grid(row=0, column=0, sticky="w")
    text_entry = ttk.Entry(text_row, textvariable=vars_["text_label_text"], width=22)
    text_entry.grid(row=0, column=1, sticky="ew", padx=(6, 8))
    attach_wizard_tip(text_entry, "text_label_text")
    text_wall_cb = ttk.Combobox(text_row, textvariable=vars_["text_label_wall"], values=wall_values, state="readonly", width=11)
    text_wall_cb.grid(row=0, column=2, sticky="w", padx=(0, 6))
    attach_wizard_tip(text_wall_cb, "text_label_pos")
    ttk.Label(text_row, text="X").grid(row=0, column=3, sticky="e")
    text_x_entry = ttk.Entry(text_row, textvariable=vars_["text_label_x"], width=7, justify="right")
    text_x_entry.grid(row=0, column=4, sticky="w", padx=(2, 6))
    ttk.Label(text_row, text="Z/Y").grid(row=0, column=5, sticky="e")
    text_y_entry = ttk.Entry(text_row, textvariable=vars_["text_label_y"], width=7, justify="right")
    text_y_entry.grid(row=0, column=6, sticky="w", padx=(2, 0))
    attach_wizard_tip(text_x_entry, "text_label_pos")
    attach_wizard_tip(text_y_entry, "text_label_pos")

    # W1746B3Z1A22: sterowanie planowaniem i kontrolą kolizji.
    layout_row = ttk.Frame(placement)
    layout_row.grid(row=5, column=0, columnspan=6, sticky="ew", pady=(7, 1))
    auto_layout_cb = ttk.Checkbutton(
        layout_row, text="AUTO rozmieść bez kolizji", variable=vars_["wizard2_auto_layout"]
    )
    auto_layout_cb.pack(side="left")
    ttk.Label(layout_row, text="  odstęp").pack(side="left")
    layout_gap_entry = ttk.Entry(layout_row, textvariable=vars_["wizard2_collision_margin"], width=5, justify="right")
    layout_gap_entry.pack(side="left", padx=(3, 1))
    ttk.Label(layout_row, text="mm   od krawędzi").pack(side="left")
    layout_edge_entry = ttk.Entry(layout_row, textvariable=vars_["wizard2_edge_margin"], width=5, justify="right")
    layout_edge_entry.pack(side="left", padx=(3, 1))
    ttk.Label(layout_row, text="mm").pack(side="left")
    for _widget in (auto_layout_cb, layout_gap_entry, layout_edge_entry):
        try:
            app.attach_field_tooltip(
                _widget,
                "Kreator 2.0 sprawdza obwiednie elementów na tej samej ścianie/panelu. "
                "AUTO zachowuje wybraną powierzchnię i szuka najbliższej wolnej pozycji; "
                "odstęp dotyczy element-element, a margines — krawędzi powierzchni."
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # FIX252D: parametry paneli FRONT/BACK przeniesiono wyżej,
    # bezpośrednio pod wybór trybu paneli. W tej dolnej sekcji zostają
    # tylko pozycje elementów startowych i napis.

    summary_text = tk.Text(summary, height=14, wrap="word", relief="flat", background="#f8fafc")
    summary_text.grid(row=0, column=0, sticky="nsew")

    # W1746B3Z1A23: graficzny podgląd dokładnie tego samego planu, który
    # podsumowanie/walidacja przekazują później do tworzenia projektu.
    layout_preview = ttk.LabelFrame(summary, text="Podgląd rozmieszczenia 2D", padding=6)
    layout_preview.grid(row=1, column=0, sticky="ew", pady=(8, 0))
    layout_preview.columnconfigure(0, weight=1)

    preview_toolbar = ttk.Frame(layout_preview)
    preview_toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 4))
    preview_toolbar.columnconfigure(8, weight=1)
    ttk.Label(preview_toolbar, text="Powierzchnia").grid(row=0, column=0, sticky="w")
    layout_preview_surface_var = tk.StringVar(
        value=(str(initial_state.get("preview_surface", "front")) if edit_mode and isinstance(initial_state, dict) else "front")
    )
    layout_preview_surface_cb = ttk.Combobox(
        preview_toolbar, textvariable=layout_preview_surface_var, state="readonly", width=14
    )
    layout_preview_surface_cb.grid(row=0, column=1, sticky="w", padx=(6, 10))
    ttk.Label(
        preview_toolbar,
        text="Ctrl+klik = wybór wielu • przeciągnij grupę • strzałki 1 mm • Shift 0,1 mm",
        foreground="#64748B",
    ).grid(row=0, column=2, sticky="w", padx=(0, 10))
    ttk.Button(
        preview_toolbar, text="Wybierz wszystko",
        command=lambda: _select_all_layout_preview(),
    ).grid(row=0, column=3, sticky="w", padx=(0, 5))
    ttk.Button(
        preview_toolbar, text="Wyczyść wybór",
        command=lambda: _clear_layout_preview_selection(),
    ).grid(row=0, column=4, sticky="w", padx=(0, 5))
    ttk.Button(
        preview_toolbar, text="Reset wybranych",
        command=lambda: _reset_selected_layout_override(),
    ).grid(row=0, column=5, sticky="w", padx=(0, 5))
    ttk.Button(
        preview_toolbar, text="Reset wszystkich",
        command=lambda: _reset_all_layout_overrides(),
    ).grid(row=0, column=6, sticky="w", padx=(0, 10))
    layout_preview_status_var = tk.StringVar(value="Brak elementów do pokazania.")
    ttk.Label(preview_toolbar, textvariable=layout_preview_status_var, foreground="#334155").grid(
        row=0, column=8, sticky="e"
    )

    # A25: drugi, kompaktowy pasek operacji grupowych. Przyciski są
    # dynamicznie blokowane, gdy wybrano za mało elementów.
    group_toolbar = ttk.Frame(layout_preview)
    group_toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 5))
    ttk.Label(group_toolbar, text="Wyrównaj:").pack(side="left")
    layout_align_buttons = []
    for _text, _mode in (
        ("U lewa", "u_min"), ("U środek", "u_center"), ("U prawa", "u_max"),
        ("V dół", "v_min"), ("V środek", "v_center"), ("V góra", "v_max"),
    ):
        _btn = ttk.Button(
            group_toolbar, text=_text, width=9,
            command=lambda mode=_mode: _apply_layout_group_operation("align", mode),
        )
        _btn.pack(side="left", padx=(4, 0))
        layout_align_buttons.append(_btn)
    ttk.Separator(group_toolbar, orient="vertical").pack(side="left", fill="y", padx=8)
    layout_distribute_buttons = []
    for _text, _axis in (("Rozłóż U", "u"), ("Rozłóż V", "v")):
        _btn = ttk.Button(
            group_toolbar, text=_text, width=10,
            command=lambda axis=_axis: _apply_layout_group_operation("distribute", axis),
        )
        _btn.pack(side="left", padx=(0, 4))
        layout_distribute_buttons.append(_btn)

    # A26: SNAP dotyczy tylko ręcznego drag na Canvasie. Nie zmienia planera
    # ani operacji wyrównania/rozkładu, dlatego ma osobny, czytelny pasek.
    snap_toolbar = ttk.Frame(layout_preview)
    snap_toolbar.grid(row=2, column=0, sticky="ew", pady=(0, 5))
    ttk.Checkbutton(
        snap_toolbar, text="SNAP podczas przeciągania", variable=vars_["wizard2_snap_enabled"]
    ).pack(side="left")
    ttk.Label(snap_toolbar, text="  zasięg").pack(side="left")
    layout_snap_tolerance_entry = ttk.Entry(
        snap_toolbar, textvariable=vars_["wizard2_snap_tolerance"], width=5, justify="right"
    )
    layout_snap_tolerance_entry.pack(side="left", padx=(3, 1))
    ttk.Label(snap_toolbar, text="mm").pack(side="left")
    ttk.Checkbutton(
        snap_toolbar, text="Prowadnice", variable=vars_["wizard2_snap_guides"]
    ).pack(side="left", padx=(12, 0))
    ttk.Checkbutton(
        snap_toolbar, text="Wymiary dynamiczne", variable=vars_["wizard2_dynamic_dimensions"],
        command=lambda: _draw_layout_preview(),
    ).pack(side="left", padx=(12, 0))
    ttk.Label(
        snap_toolbar,
        text="  SNAP: środek/krawędzie/sąsiedzi • wymiary: krawędzie + najbliższy clearance",
        foreground="#64748B",
    ).pack(side="left", padx=(8, 0))

    layout_preview_canvas = tk.Canvas(
        layout_preview, height=280, background="#FFFFFF", highlightthickness=1,
        highlightbackground="#CBD5E1", takefocus=True, cursor="crosshair"
    )
    layout_preview_canvas.grid(row=3, column=0, sticky="ew")

    layout_preview_dimension_var = tk.StringVar(value="")
    ttk.Label(
        layout_preview, textvariable=layout_preview_dimension_var, foreground="#0F766E",
        justify="left", wraplength=1040
    ).grid(row=4, column=0, sticky="ew", pady=(4, 0))

    layout_preview_issue_var = tk.StringVar(value="")
    ttk.Label(
        layout_preview, textvariable=layout_preview_issue_var, foreground="#B91C1C",
        justify="left", wraplength=1040
    ).grid(row=5, column=0, sticky="ew", pady=(2, 0))

    def parse_mm(key, default):
        try:
            value = float(str(vars_[key].get()).replace(",", "."))
        except (TypeError, ValueError):
            value = float(default)
        if not math.isfinite(value):
            raise ValueError(f"{key}: wpisz skończoną liczbę w mm")
        return value

    def parse_pos_mm(key, default):
        """Pozycja z kreatora: liczba w mm albo 'środek/center/auto'."""
        raw = str(vars_[key].get()).strip().lower().replace(",", ".")
        if raw in ("", "środek", "srodek", "center", "centre", "auto"):
            return float(default)
        try:
            return float(raw)
        except Exception:
            return float(default)

    def parse_auto_mm(key, default):
        """Wymiar z kreatora: liczba w mm albo 'auto/środek'."""
        raw = str(vars_[key].get()).strip().lower().replace(",", ".")
        if raw in ("", "auto", "środek", "srodek", "center", "centre"):
            return float(default)
        try:
            return float(raw)
        except Exception:
            return float(default)

    def start_count(key, default=1, max_count=20):
        """FIX251N: bezpiecznie odczytuje ilość elementu startowego z kreatora."""
        raw_key = f"{key}_count"
        try:
            raw = str(vars_.get(raw_key, tk.StringVar(value=str(default))).get()).strip().replace(",", ".")
            value = int(float(raw))
        except Exception:
            value = int(default)
        return max(1, min(int(max_count), value))

    def count_suffix(name, idx, total):
        return name if int(total) <= 1 else f"{name} {idx + 1}"

    def spread_offsets(total, spacing):
        total = max(1, int(total))
        if total == 1:
            return [0.0]
        center = (total - 1) / 2.0
        return [(i - center) * float(spacing) for i in range(total)]

    def wizard_instances(feature_key, wall_key, a_key, b_key, default_b, spacing=12.0):
        """Zwraca efektywne pozycje elementów startowych po planerze 2.0.

        Lokalna oś U to X dla FRONT/BACK/LID/BOTTOM i Y dla LEFT/RIGHT.
        Gdy AUTO jest wyłączone, zachowanie pozostaje ręczne, ale konwersja
        LEFT/RIGHT jest poprawna (U trafia do pola ``y`` rekordu CaseLab).
        """
        total = start_count(feature_key)
        wall = wall_value(wall_key)
        base_u = parse_pos_mm(a_key, 0)
        base_v = parse_pos_mm(b_key, default_b)
        offsets = spread_offsets(total, spacing)
        try:
            plan = current_layout_plan()
            placement_map = plan.get("placement_map", {})
        except Exception:
            placement_map = {}
        for idx, dx in enumerate(offsets):
            p = placement_map.get((feature_key, idx))
            if p is not None and p.valid:
                u, vv = p.u, p.v
            else:
                u, vv = base_u + dx, base_v
            x, y, z = local_to_project(wall, u, vv)
            yield idx, total, wall, x, y, z

    def wall_value(key, default="front"):
        """Zwraca ścianę wybraną w kreatorze.

        FIX250I: dopuszczamy także panel_front/panel_back jako miejsce
        dodania elementu startowego. Wpisy z odstępem są normalizowane,
        żeby użytkownik mógł widzieć/czytać je jak zwykłą nazwę panelu.
        """
        value = str(vars_.get(key, tk.StringVar(value=default)).get()).strip().lower().replace(" ", "_")
        aliases = {
            "panel_przód": "panel_front",
            "panel_przod": "panel_front",
            "front_panel": "panel_front",
            "panel_tył": "panel_back",
            "panel_tyl": "panel_back",
            "back_panel": "panel_back",
        }
        value = aliases.get(value, value)
        if value not in (
            "front", "back", "left", "right", "lid", "bottom",
            "front_inside", "back_inside", "left_inside", "right_inside",
            "lid_inside", "bottom_inside",
            "panel_front", "panel_back"
        ):
            return default
        return value

    def wall_coords(wall, pos_a, pos_b, default_b):
        """Zwraca x/y/z zgodne z konwencją CaseLab dla danej powierzchni."""
        u = parse_pos_mm(pos_a, 0)
        v = parse_pos_mm(pos_b, default_b)
        return local_to_project(wall, u, v)

    def wall_pos_text(wall_key, a_key, b_key):
        w = wall_value(wall_key)
        first_axis = "Y" if w in ("left", "left_inside", "right", "right_inside") else "X"
        second_axis = "Y" if w in ("lid", "lid_inside", "bottom", "bottom_inside") else "Z"
        return f"{w.upper()} {first_axis}={vars_[a_key].get()} {second_axis}={vars_[b_key].get()}"

    def wizard_panel_targets():
        """Sprawdza, czy któryś włączony element startowy jest kierowany na panel.

        Gdy tak jest, kreator automatycznie włącza odpowiedni panel,
        żeby otwór/napis nie trafił do niewidocznego lub nieaktywnego miejsca.
        """
        pairs = [
            ("usb_c", "usb_c_wall"),
            ("micro_usb", "micro_usb_wall"),
            ("switch_rect", "switch_wall"),
            ("power", "power_wall"),
            ("ethernet", "ethernet_wall"),
            ("db9", "db9_wall"),
            ("cable", "cable_wall"),
            ("led", "led_wall"),
            ("lightpipe", "lightpipe_wall"),
            ("button", "button_wall"),
            ("oled", "oled_wall"),
            ("text_label", "text_label_wall"),
        ]
        need_front = False
        need_back = False
        for feature_key, wall_key in pairs:
            try:
                if not vars_[feature_key].get():
                    continue
            except Exception:
                continue
            w = wall_value(wall_key)
            if w == "panel_front":
                need_front = True
            elif w == "panel_back":
                need_back = True
        return need_front, need_back

    def computed_values():
        board_w = parse_mm("board_w", 80)
        board_l = parse_mm("board_l", 50)
        board_th = parse_mm("board_th", 1.6)
        board_h = parse_mm("board_h", 14)
        side = parse_mm("side_margin", 8)
        top = parse_mm("top_margin", 10)
        bottom = parse_mm("bottom_margin", 4)
        under_h = parse_mm("pcb_under_h", 4)
        battery_lipo_enabled = bool(vars_.get("battery_lipo_enabled_wizard", tk.BooleanVar(value=False)).get())
        battery_lipo_h = parse_mm("battery_lipo_h_wizard", 6.0) if battery_lipo_enabled else 0.0
        battery_lipo_clearance = parse_mm("battery_lipo_clearance_wizard", 0.8) if battery_lipo_enabled else 0.0
        battery_lipo_pocket_enabled = bool(vars_.get("battery_lipo_pocket_enabled_wizard", tk.BooleanVar(value=False)).get())
        battery_lipo_pocket_wall = parse_mm("battery_lipo_pocket_wall_wizard", 3.0) if battery_lipo_enabled else 3.0
        battery_lipo_pocket_h = parse_mm("battery_lipo_pocket_h_wizard", 8.0) if battery_lipo_enabled else 0.0
        battery_lipo_pocket_gap = parse_mm("battery_lipo_pocket_gap_wizard", 0.6) if battery_lipo_enabled else 0.0
        if battery_lipo_enabled and bool(vars_.get("battery_lipo_auto_raise_pcb_wizard", tk.BooleanVar(value=True)).get()):
            # Pod PCB musi zostać miejsce na LiPo. Dla wnęki doliczamy jej sufit i część wystającą ponad dno.
            required_under = battery_lipo_h + battery_lipo_clearance
            if battery_lipo_pocket_enabled:
                pocket_roof_th = min(max(0.8, battery_lipo_pocket_wall * 0.65), 1.4)
                battery_space_h = max(battery_lipo_h + battery_lipo_pocket_gap, 1.0)
                pocket_total_h = max(min(max(battery_lipo_pocket_h, 1.0), battery_space_h + pocket_roof_th + 0.6), battery_space_h + pocket_roof_th)
                required_under = max(required_under, max(pocket_total_h - bottom, 0.0) + battery_lipo_clearance)
            under_h = max(under_h, required_under)
        connector_auto = bool(vars_.get("connector_offset_auto", tk.BooleanVar(value=False)).get())
        front_overhang = parse_mm("front_connector_overhang", 0) if connector_auto else 0.0
        back_overhang = parse_mm("back_connector_overhang", 0) if connector_auto else 0.0
        front_target_gap = parse_mm("front_connector_target_gap", 1.2) if connector_auto else side
        back_target_gap = parse_mm("back_connector_target_gap", 1.2) if connector_auto else side
        front_target_gap = max(front_target_gap, 0.2)
        back_target_gap = max(back_target_gap, 0.2)
        pcb_y_offset = parse_mm("pcb_y_offset", 0)
        if connector_auto:
            # FIX250U:
            # Stare liczenie zostawiało pełny margines Y po obu stronach PCB,
            # przez co USB-C/back i czoło DB9/front były ok. 8 mm od paneli.
            # Teraz case_l liczymy z realnych wystawań złączy i docelowych luzów,
            # a offset ustawia PCB tak, aby oba końce były wyrównane do paneli.
            pcb_y_offset = (front_overhang - back_overhang + front_target_gap - back_target_gap) / 2.0
        wall_common = parse_mm("wall", 2.4)
        if bool(vars_.get("wall_individual", tk.BooleanVar(value=False)).get()):
            wall_front = parse_mm("wall_front_wizard", wall_common)
            wall_back = parse_mm("wall_back_wizard", wall_common)
            wall_left = parse_mm("wall_left_wizard", wall_common)
            wall_right = parse_mm("wall_right_wizard", wall_common)
        else:
            wall_front = wall_back = wall_left = wall_right = wall_common
        # Wartość pomocnicza dla starszych fragmentów kreatora: najgrubsza ścianka
        # daje bezpieczne ograniczenia dla słupków i zaokrągleń.
        _need_panel_front, _need_panel_back = wizard_panel_targets()
        front_recessed_panel = (bool(vars_.get("front_panel", tk.BooleanVar(value=False)).get()) or _need_panel_front) and vars_["front_panel_mount"].get() == "wpuszczany od przodu"
        back_recessed_panel = (bool(vars_.get("back_panel", tk.BooleanVar(value=False)).get()) or _need_panel_back) and vars_["back_panel_mount"].get() == "wpuszczany od przodu"
        try:
            panel_recess_safe_wall = float(str(app.entries["panel_recess_keep_wall"].get()).replace(",", "."))
        except Exception:
            panel_recess_safe_wall = 1.2
        panel_recess_safe_wall = max(panel_recess_safe_wall, 0.1)
        panel_recess_wizard_depth = 3.4
        try:
            wizard_panel_th = max(parse_mm("thin_back_panel_th", 1.2), 0.6) if bool(vars_.get("thin_back_panel", tk.BooleanVar(value=False)).get()) else 1.2
        except Exception:
            wizard_panel_th = 1.2
        # FIX252Q/FIX252Y: minimalna ściana pod wpust to realny wpust panelu,
        # a nie pełna zadana głębokość 3.4 mm. Dla panelu 1.2 mm daje to 1.2 + 1.2 = 2.4 mm.
        panel_recess_min_wall = min(panel_recess_wizard_depth, wizard_panel_th) + panel_recess_safe_wall
        if front_recessed_panel:
            wall_front = max(wall_front, panel_recess_min_wall)
        if back_recessed_panel:
            wall_back = max(wall_back, panel_recess_min_wall)
        wall = max(wall_front, wall_back, wall_left, wall_right)
        mat = vars_["material"].get()
        clearance = {"PLA": 0.22, "PETG": 0.30, "ABS/ASA": 0.38}.get(mat, 0.30)
        panel_clearance = parse_mm("panel_clearance_wizard", {"PLA": 0.35, "PETG": 0.40, "ABS/ASA": 0.50}.get(mat, 0.35))
        # FIX251P: domyślny wolny środek ramki = szerokość PCB + boczny zapas montażowy.
        front_relief_w = parse_auto_mm("front_panel_center_relief_w", board_w + 4.0)
        back_relief_w = parse_auto_mm("back_panel_center_relief_w", board_w + 4.0)
        corner_r = parse_mm("corner_r", 5)
        # FIX251W:
        # Margines boczny PCB ma oznaczać realny odstęp płytki od ścian LEFT/RIGHT.
        # Poprzedni FIX251U powiększał całe wnętrze o 2*R narożnika, żeby ramki paneli
        # nie wchodziły w zaokrąglenia. To dawało sytuację: ustawione 1 mm, a audyt pokazywał 7 mm.
        # Teraz szerokość obudowy wraca do PCB + 2*margines + ściany, a ramki/poprzeki paneli
        # są ograniczane/rozcinane przez funkcje geometrii paneli. Jeśli przy dużym R zabraknie
        # miejsca na pełny wolny środek, audyt ma to sygnalizować, ale nie powiększamy PCB X „po cichu”.
        # W1746B3Z1A19 — od tego miejsca rdzeń wymiarów liczy czysty silnik
        # Kreatora 2.0. UI przekazuje zwykłe wartości i nie jest modyfikowane
        # podczas samego przeliczania/podglądu.
        engine_input = {key: var.get() for key, var in vars_.items()}
        engine_input.update({
            "panel_recess_safe_wall": panel_recess_safe_wall,
            "wizard_panel_th": wizard_panel_th,
            "front_recessed_panel": front_recessed_panel,
            "back_recessed_panel": back_recessed_panel,
        })
        core = compute_core_geometry(engine_input)
        # Silnik 2.0 może zwiększyć top/under_h na podstawie realnej zajętości
        # LiPo i TFT. UI nie jest modyfikowane podczas samego przeliczania.
        top = core["top"]
        under_h = core["under_h"]
        pcb_y_offset = core["pcb_y_offset"]
        wall = core["wall"]
        wall_front = core["wall_front"]
        wall_back = core["wall_back"]
        wall_left = core["wall_left"]
        wall_right = core["wall_right"]
        clearance = core["clearance"]
        if bool(vars_.get("technology_auto_clearances_wizard", tk.BooleanVar(value=True)).get()):
            panel_clearance = core["panel_clearance_default"]
        case_w = core["case_w"]
        case_l = core["case_l"]
        case_h = core["case_h"]
        return {
            "board_w": board_w,
            "board_l": board_l,
            "board_th": board_th,
            "board_h": board_h,
            "side": side,
            "top": top,
            "bottom": bottom,
            "under_h": under_h,
            "battery_lipo_enabled": battery_lipo_enabled,
            "battery_lipo_h": battery_lipo_h,
            "battery_lipo_clearance": battery_lipo_clearance,
            "battery_lipo_pocket_enabled": battery_lipo_pocket_enabled,
            "battery_lipo_pocket_wall": battery_lipo_pocket_wall,
            "battery_lipo_pocket_h": battery_lipo_pocket_h,
            "battery_lipo_pocket_gap": battery_lipo_pocket_gap,
            "front_overhang": front_overhang,
            "back_overhang": back_overhang,
            "front_target_gap": front_target_gap,
            "back_target_gap": back_target_gap,
            "pcb_y_offset": pcb_y_offset,
            "wall": wall,
            "wall_common": wall_common,
            "wall_front": wall_front,
            "wall_back": wall_back,
            "wall_left": wall_left,
            "wall_right": wall_right,
            "front_recessed_panel": front_recessed_panel,
            "back_recessed_panel": back_recessed_panel,
            "panel_recess_safe_wall": panel_recess_safe_wall,
            "panel_recess_min_wall": panel_recess_min_wall,
            "clearance": clearance,
            "panel_clearance": panel_clearance,
            "corner_r": corner_r,
            "front_panel_near_pcb": bool(vars_.get("front_panel_near_pcb", tk.BooleanVar(value=False)).get()),
            "back_panel_near_pcb": bool(vars_.get("back_panel_near_pcb", tk.BooleanVar(value=False)).get()),
            "front_panel_center_relief_w": front_relief_w,
            "back_panel_center_relief_w": back_relief_w,
            "case_w": case_w,
            "case_l": case_l,
            "case_h": case_h,
            "split_z": core["split_z"],
            "split_upper_h": core["split_upper_h"],
            "split_mode": core["split_mode"],
            "split_reason": core["split_reason"],
            "split_protected_low": core["split_protected_low"],
            "split_protected_high": core["split_protected_high"],
            "split_zones": core["split_zones"],
            "technology_profile": core["technology_profile"],
            "technology_factor": core["technology_factor"],
            "lightpipe_clearance_side": core["lightpipe_clearance_side"],
            "bezel_fit_clearance_side": core["bezel_fit_clearance_side"],
            "press_fit_clearance_side": core["press_fit_clearance_side"],
            "display_on_lid": core["display_on_lid"],
            "display_depth": core["display_depth"],
            "display_inside_clearance": core["display_inside_clearance"],
            "display_required_top": core["display_required_top"],
            "footprint_sources": core["footprint_sources"],
            "design_notes": core["design_notes"],
        }

    # W1746B3Z1A22 — wspólny plan rozmieszczenia używany przez podsumowanie,
    # walidację i finalne tworzenie projektu.
    layout_plan_cache = {"signature": None, "plan": None, "apply_plan": None}

    # W1746B3Z1A24 — ręczne korekty z graficznego podglądu nie są wciskane
    # z powrotem do jednego pola X/Z formularza. To ważne dla wielu instancji:
    # każda sztuka może mieć własną pozycję. Klucz = (feature_key, index), a
    # wartość = (surface, preferred_u, preferred_v). Planer A22 nadal wyznacza
    # finalne Placement i dokładnie ten plan jest później aplikowany.
    layout_manual_overrides = (
        manual_overrides_from_state(initial_state, include_surface=True) if edit_mode and isinstance(initial_state, dict) else {}
    )

    def _layout_override_signature():
        return tuple(
            sorted(
                (str(key), int(index), str(value[0]), round(float(value[1]), 4), round(float(value[2]), 4))
                for (key, index), value in layout_manual_overrides.items()
            )
        )

    def _layout_preferred(feature_key, index, surface, u, v):
        override = layout_manual_overrides.get((str(feature_key), int(index)))
        if override is not None and str(override[0]) == str(surface):
            return float(override[1]), float(override[2])
        return float(u), float(v)

    def _layout_make_item(feature_key, index, label, surface, u, v, width, height, movable=True):
        pu, pv = _layout_preferred(feature_key, index, surface, u, v)
        return LayoutItem(
            str(feature_key), int(index), str(label), str(surface),
            pu, pv, max(float(width), 0.1), max(float(height), 0.1), bool(movable),
        )

    def _invalidate_layout_plan():
        layout_plan_cache["signature"] = None
        layout_plan_cache["plan"] = None
        # apply_plan jest ustawiane wyłącznie podczas finalnej walidacji.
        layout_plan_cache["apply_plan"] = None

    def _panel_layout_bounds(prefix, v):
        side_relief = float(v.get(f"{prefix}_panel_center_relief_w", v["board_w"] + 4.0) or (v["board_w"] + 4.0))
        auto_w = min(
            max(v["board_w"] + 4.0, side_relief, 30.0),
            max(v["case_w"] - v.get("wall_left", v["wall"]) - v.get("wall_right", v["wall"]), 10.0),
        )
        panel_w = parse_auto_mm(f"{prefix}_panel_w_wizard", auto_w)
        panel_h = parse_auto_mm(f"{prefix}_panel_h_wizard", min(v["case_h"] - 8.0, 24.0))
        panel_x = parse_pos_mm(f"{prefix}_panel_x_wizard", 0.0)
        panel_z = parse_pos_mm(f"{prefix}_panel_z_wizard", v["case_h"] / 2.0)
        try:
            raw_z = str(vars_[f"{prefix}_panel_z_wizard"].get()).strip().lower().replace(",", ".")
            if str(vars_["panel_z_mode_wizard"].get()).strip().lower().startswith("d") and raw_z not in ("", "środek", "srodek", "center", "centre", "auto"):
                panel_z = float(raw_z) + panel_h / 2.0
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return panel_x, panel_z, max(panel_w, 0.1), max(panel_h, 0.1)

    def _layout_surface_bounds(v, edge_margin):
        """Bezpieczne lokalne zakresy U/V dla powierzchni Kreatora 2.0."""
        corner_r = max(float(v.get("corner_r", 0.0) or 0.0), 0.0)
        edge = max(float(edge_margin), 0.0)
        # SurfaceBounds nie zawiera samego edge_margin (ten nakłada planer),
        # ale odsuwamy płaskie ściany od zaokrąglonych narożników o brakującą
        # część promienia. Łączny bezpieczny odstęp = max(edge, corner_r).
        extra_corner = max(corner_r - edge, 0.0)
        half_w = max(v["case_w"] / 2.0, 0.1)
        half_l = max(v["case_l"] / 2.0, 0.1)
        case_h = max(v["case_h"], 0.1)
        bounds = {
            "front": SurfaceBounds("front", -half_w + extra_corner, half_w - extra_corner, 0.0, case_h),
            "back": SurfaceBounds("back", -half_w + extra_corner, half_w - extra_corner, 0.0, case_h),
            "left": SurfaceBounds("left", -half_l + extra_corner, half_l - extra_corner, 0.0, case_h),
            "right": SurfaceBounds("right", -half_l + extra_corner, half_l - extra_corner, 0.0, case_h),
            # Dla LID/BOTTOM stosujemy bezpieczny środkowy prostokąt. To jest
            # celowo konserwatywne przy dużym R i zapobiega wejściu w narożnik.
            "lid": SurfaceBounds("lid", -half_w + extra_corner, half_w - extra_corner, -half_l + extra_corner, half_l - extra_corner),
            "bottom": SurfaceBounds("bottom", -half_w + extra_corner, half_w - extra_corner, -half_l + extra_corner, half_l - extra_corner),
        }
        for base in ("front", "back", "left", "right", "lid", "bottom"):
            b = bounds[base]
            bounds[f"{base}_inside"] = SurfaceBounds(f"{base}_inside", b.u_min, b.u_max, b.v_min, b.v_max)
        for prefix, surface in (("front", "panel_front"), ("back", "panel_back")):
            px, pz, pw, ph = _panel_layout_bounds(prefix, v)
            bounds[surface] = SurfaceBounds(surface, px - pw / 2.0, px + pw / 2.0, pz - ph / 2.0, pz + ph / 2.0)
        return bounds

    def _layout_add_repeated(items, feature_key, label, wall_key, a_key, b_key, default_v, spacing, width, height):
        if not bool(vars_[feature_key].get()):
            return
        wall = wall_value(wall_key)
        base_u = parse_pos_mm(a_key, 0.0)
        base_v = parse_pos_mm(b_key, default_v)
        total = start_count(feature_key)
        for idx, du in enumerate(spread_offsets(total, spacing)):
            items.append(_layout_make_item(
                feature_key, idx, count_suffix(label, idx, total), wall,
                base_u + du, base_v, width, height, True,
            ))

    def _build_layout_items(v):
        items = []
        z_mid = max(v["case_h"] / 2.0, 8.0)
        round_case = "Okrągła" in vars_["project_type"].get()
        try:
            usb_w, usb_h = preset_envelope(USB_C_PRESET, service=wizard2_preset_service)
        except Exception:
            usb_w, usb_h = 12.0, 6.0
        try:
            micro_w, micro_h = preset_envelope(MICRO_USB_PRESET, service=wizard2_preset_service)
        except Exception:
            micro_w, micro_h = 9.0, 4.0
        try:
            db9_w, db9_h = preset_envelope(DB9_PRESET, service=wizard2_preset_service)
        except Exception:
            db9_w, db9_h = 28.2, 9.2
        try:
            lp_w, lp_h = preset_envelope(
                LIGHTPIPE_PRESET,
                lightpipe_clearance_side=float(v.get("lightpipe_clearance_side", 0.25)),
                service=wizard2_preset_service,
            )
        except Exception:
            lp_w, lp_h = 8.5, 3.5

        # Elementy ścian/paneli, które w istniejącym generatorze są pomijane
        # dla obudowy okrągłej, również nie biorą udziału w planie.
        if not round_case:
            _layout_add_repeated(items, "usb_c", "USB-C", "usb_c_wall", "usb_c_x", "usb_c_z", z_mid, 18.0, usb_w, usb_h)
            _layout_add_repeated(items, "micro_usb", "Micro USB", "micro_usb_wall", "micro_usb_x", "micro_usb_z", z_mid, 14.0, micro_w, micro_h)
            _layout_add_repeated(items, "power", "Zasilanie DC", "power_wall", "power_x", "power_z", z_mid, 16.0, 8.0, 8.0)
            _layout_add_repeated(items, "ethernet", "RJ45", "ethernet_wall", "ethernet_x", "ethernet_z", z_mid + 1.0, 24.0, 16.0, 14.0)
            _layout_add_repeated(items, "db9", "DB9", "db9_wall", "db9_x", "db9_z", z_mid, 48.0, db9_w, db9_h)
            _layout_add_repeated(items, "cable", "Przepust przewodu", "cable_wall", "cable_x", "cable_z", max(z_mid - 2.0, 7.0), 16.0, 12.0, 6.0)
            _layout_add_repeated(items, "switch_rect", "Przełącznik", "switch_wall", "switch_x", "switch_z", z_mid, 20.0, 13.0, 8.0)

            if bool(vars_["vent_side"].get()):
                wall = wall_value("vent_side_wall", "left")
                preset_name = str(vars_["vent_side_preset_wizard"].get() or DEFAULT_VENT_SIDE_PRESET)
                try:
                    vent_w, vent_h = ventilation_preset_envelope(preset_name, service=wizard2_preset_service)
                except Exception:
                    preset_name = DEFAULT_VENT_SIDE_PRESET
                    vent_w, vent_h = ventilation_preset_envelope(preset_name, service=wizard2_preset_service)
                total = start_count("vent_side")
                base_u = parse_pos_mm("vent_side_x", 0.0)
                base_v = parse_pos_mm("vent_side_z", z_mid)
                spacing = max(float(vent_w) + max(parse_mm("wizard2_collision_margin", 2.0), 0.0) + 2.0, 18.0)
                for idx, du in enumerate(spread_offsets(total, spacing)):
                    items.append(_layout_make_item("vent_side", idx, count_suffix(preset_name, idx, total), wall, base_u + du, base_v, vent_w, vent_h, True))

            if bool(vars_["decor_side"].get()):
                wall = wall_value("decor_side_wall", "right")
                preset_name = str(vars_["decor_side_preset_wizard"].get() or DEFAULT_DECOR_SIDE_PRESET)
                try:
                    decor_w, decor_h = decorative_preset_envelope(preset_name, service=wizard2_preset_service)
                except Exception:
                    preset_name = DEFAULT_DECOR_SIDE_PRESET
                    decor_w, decor_h = decorative_preset_envelope(preset_name, service=wizard2_preset_service)
                total = start_count("decor_side")
                base_u = parse_pos_mm("decor_side_x", 0.0)
                base_v = parse_pos_mm("decor_side_z", z_mid)
                spacing = max(float(decor_w) + max(parse_mm("wizard2_collision_margin", 2.0), 0.0) + 2.0, 18.0)
                for idx, du in enumerate(spread_offsets(total, spacing)):
                    items.append(_layout_make_item("decor_side", idx, count_suffix(preset_name, idx, total), wall, base_u + du, base_v, decor_w, decor_h, True))

        _layout_add_repeated(items, "led", "LED 5 mm", "led_wall", "led_x", "led_y", 0.0, 10.0, 5.2, 5.2)
        _layout_add_repeated(items, "lightpipe", "Light-pipe", "lightpipe_wall", "lightpipe_x", "lightpipe_y", 0.0, 18.0, lp_w, lp_h)
        _layout_add_repeated(items, "button", "Przycisk 6 mm", "button_wall", "button_x", "button_y", 0.0, 14.0, 6.2, 6.2)

        if bool(vars_["vent_lid"].get()):
            preset_name = str(vars_["vent_lid_preset_wizard"].get() or DEFAULT_VENT_LID_PRESET)
            try:
                vent_w, vent_h = ventilation_preset_envelope(preset_name, service=wizard2_preset_service)
            except Exception:
                preset_name = DEFAULT_VENT_LID_PRESET
                vent_w, vent_h = ventilation_preset_envelope(preset_name, service=wizard2_preset_service)
            total = start_count("vent_lid")
            base_u = parse_pos_mm("vent_lid_x", 0.0)
            base_v = parse_pos_mm("vent_lid_y", 0.0)
            spacing = max(float(vent_w) + max(parse_mm("wizard2_collision_margin", 2.0), 0.0) + 2.0, 18.0)
            for idx, du in enumerate(spread_offsets(total, spacing)):
                items.append(_layout_make_item("vent_lid", idx, count_suffix(preset_name, idx, total), "lid", base_u + du, base_v, vent_w, vent_h, True))

        if bool(vars_["decor_lid"].get()):
            preset_name = str(vars_["decor_lid_preset_wizard"].get() or DEFAULT_DECOR_LID_PRESET)
            try:
                decor_w, decor_h = decorative_preset_envelope(preset_name, service=wizard2_preset_service)
            except Exception:
                preset_name = DEFAULT_DECOR_LID_PRESET
                decor_w, decor_h = decorative_preset_envelope(preset_name, service=wizard2_preset_service)
            total = start_count("decor_lid")
            base_u = parse_pos_mm("decor_lid_x", 0.0)
            base_v = parse_pos_mm("decor_lid_y", 0.0)
            spacing = max(float(decor_w) + max(parse_mm("wizard2_collision_margin", 2.0), 0.0) + 2.0, 18.0)
            for idx, du in enumerate(spread_offsets(total, spacing)):
                items.append(_layout_make_item("decor_lid", idx, count_suffix(preset_name, idx, total), "lid", base_u + du, base_v, decor_w, decor_h, True))

        # A38: kompletny motyw obudowy jest nadal zbiorem zwykłych instancji
        # bibliotecznych. Każda rola dostaje osobny LayoutItem, więc planer
        # może odsunąć ją od USB/DB9/wentylacji bez rozrywania jej compoundu.
        if not round_case and any(bool(vars_[key].get()) for key in ("theme_lid", "theme_front", "theme_back", "theme_left", "theme_right")):
            theme_name = str(vars_["theme_kit_name_wizard"].get() or DEFAULT_CASE_THEME_KIT)
            theme_components = case_theme_kit_components(theme_name, service=wizard2_preset_service)
            theme_layout_specs = (
                ("theme_lid", "lid", "lid", "theme_lid_x", "theme_lid_y", 0.0),
                ("theme_front", "front", "front", "theme_front_x", "theme_front_z", z_mid),
                ("theme_back", "back", "back", "theme_back_x", "theme_back_z", z_mid),
                ("theme_left", "side", "left", "theme_left_x", "theme_left_z", z_mid),
                ("theme_right", "side", "right", "theme_right_x", "theme_right_z", z_mid),
            )
            for feature_key, role, surface, u_key, v_key, default_v in theme_layout_specs:
                if not bool(vars_[feature_key].get()):
                    continue
                preset_name = theme_components.get(role, "")
                if not preset_name:
                    continue
                try:
                    kit_w, kit_h = case_theme_component_envelope(preset_name, service=wizard2_preset_service)
                except Exception:
                    continue
                base_u = parse_pos_mm(u_key, 0.0)
                base_v = parse_pos_mm(v_key, default_v)
                items.append(_layout_make_item(
                    feature_key, 0, f"{theme_name} / {surface.upper()}", surface,
                    base_u, base_v, kit_w, kit_h, True,
                ))

        if bool(vars_["sensor_holes"].get()):
            total = start_count("sensor_holes")
            for idx, du in enumerate(spread_offsets(total, 32.0)):
                # 3 otwory Ø4: X=-10/0/10 => obwiednia 24 x 4 mm.
                items.append(_layout_make_item("sensor_holes", idx, count_suffix("Czujnik", idx, total), "lid", du, 18.0, 24.0, 4.0, True))

        if bool(vars_["oled"].get()):
            wall = wall_value("oled_wall", "lid")
            total = start_count("oled")
            selected = str(vars_["display_preset_wizard"].get() or DEFAULT_DISPLAY_PRESET)
            try:
                spec = display_geometry(selected, service=wizard2_preset_service)
            except Exception:
                spec = display_geometry(DEFAULT_DISPLAY_PRESET, service=wizard2_preset_service)
            # A27: dla pojedynczego wyświetlacza na LID rezerwujemy cały
            # finalny zespół CaseLab (kieszeń/moduł + słupki), nie tylko okno.
            # Dla wielu ekranów / innych ścian nadal wystarcza obrys biblioteczny.
            if wall == "lid" and total == 1:
                disp_w, disp_h = lid_display_assembly_envelope(spec)
            else:
                disp_w = max(float(spec.get("module_w", spec.get("window_w", 1.0))), 0.1)
                disp_h = max(float(spec.get("module_h", spec.get("window_h", 1.0))), 0.1)
            base_u = parse_pos_mm("oled_x", 0.0)
            base_v = parse_pos_mm("oled_y", 0.0 if wall in ("lid", "bottom") else z_mid)
            for idx, du in enumerate(spread_offsets(total, 38.0)):
                items.append(_layout_make_item("oled", idx, count_suffix("OLED/TFT", idx, total), wall, base_u + du, base_v, disp_w, disp_h, True))
        return items

    def current_layout_plan(v=None, *, force=False):
        if layout_plan_cache.get("apply_plan") is not None and not force:
            return layout_plan_cache["apply_plan"]
        if v is None:
            v = computed_values()
        auto_place = bool(vars_["wizard2_auto_layout"].get())
        collision_margin = max(parse_mm("wizard2_collision_margin", 2.0), 0.0)
        edge_margin = max(parse_mm("wizard2_edge_margin", 3.0), 0.0)
        signature = (
            tuple((key, repr(var.get())) for key, var in vars_.items()),
            round(float(v.get("case_w", 0.0)), 4), round(float(v.get("case_l", 0.0)), 4),
            round(float(v.get("case_h", 0.0)), 4), round(float(v.get("corner_r", 0.0)), 4),
            round(float(v.get("lightpipe_clearance_side", 0.0)), 4),
            _layout_override_signature(),
        )
        if not force and layout_plan_cache.get("signature") == signature and layout_plan_cache.get("plan") is not None:
            return layout_plan_cache["plan"]
        bounds = _layout_surface_bounds(v, edge_margin)
        items = _build_layout_items(v)
        plan = plan_layout(
            bounds, items,
            auto_place=auto_place,
            collision_margin=collision_margin,
            edge_margin=edge_margin,
            grid_step=2.0,
        )
        plan["bounds"] = bounds
        layout_plan_cache["signature"] = signature
        layout_plan_cache["plan"] = plan
        return plan

    def _layout_local_position(feature_key, index, surface, fallback_u, fallback_v):
        try:
            p = current_layout_plan().get("placement_map", {}).get((feature_key, int(index)))
            if p is not None and p.valid:
                return p.surface, float(p.u), float(p.v)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return surface, float(fallback_u), float(fallback_v)

    def _layout_placement_text(p):
        surface = str(p.surface)
        axis_u = "Y" if surface in ("left", "left_inside", "right", "right_inside") else "X"
        axis_v = "Y" if surface in ("lid", "lid_inside", "bottom", "bottom_inside") else "Z"
        moved = "AUTO → " if p.moved else ""
        return f"{moved}{surface.upper()} {axis_u}={p.u:.1f} {axis_v}={p.v:.1f}"

    _layout_preview_state = {
        "plan": None, "scene": None,
        # ``selected`` pozostaje elementem głównym dla kompatybilności A24;
        # ``selected_ids`` zawiera pełny wybór wielokrotny A25.
        "selected": None, "selected_ids": set(),
        "dragging": False, "drag_anchor": (0.0, 0.0), "drag_origins": {},
        # A26: snapshot początku drag gwarantuje, że SNAP koryguje jeden sztywny
        # wektor i nie akumuluje błędu podczas kolejnych przeliczeń LIVE.
        "drag_selected_rects": (), "drag_other_rects": (), "drag_scene": None,
        "snap_guides": (),
        "dimensions": None,
    }

    def _draw_layout_preview(plan=None):
        """Rysuje interaktywny widok bez własnego liczenia pozycji finalnych."""
        if plan is None:
            plan = _layout_preview_state.get("plan")
        if not plan:
            return
        _layout_preview_state["plan"] = plan

        active = surface_choices(plan)
        bounds = plan.get("bounds", {}) or {}
        # Użytkownik może podejrzeć także pustą powierzchnię. Najpierw pokazujemy
        # jednak te, na których faktycznie znajdują się elementy.
        available = list(active)
        for surface in SURFACE_ORDER:
            if surface in bounds and "_inside" not in surface and surface not in available:
                available.append(surface)
        for surface in sorted(bounds):
            if surface not in available and "_inside" not in surface:
                available.append(surface)
        layout_preview_surface_cb.configure(values=available)

        selected = str(layout_preview_surface_var.get() or "")
        if selected not in available:
            selected = active[0] if active else (available[0] if available else "")
            layout_preview_surface_var.set(selected)

        canvas = layout_preview_canvas
        canvas.delete("all")
        if not selected:
            layout_preview_status_var.set("Brak powierzchni do pokazania.")
            layout_preview_dimension_var.set("")
            layout_preview_issue_var.set("")
            return

        width = max(canvas.winfo_width(), 720)
        height = max(canvas.winfo_height(), 280)
        scene = build_preview_scene(plan, selected, canvas_width=width, canvas_height=height, padding=34)
        _layout_preview_state["scene"] = scene
        if scene is None:
            canvas.create_text(width / 2, height / 2, text="Brak geometrii tej powierzchni", fill="#64748B")
            layout_preview_status_var.set(selected.upper())
            layout_preview_dimension_var.set("")
            layout_preview_issue_var.set("")
            return

        x0, y0, x1, y1 = scene.surface_box
        canvas.create_rectangle(x0, y0, x1, y1, fill="#F8FAFC", outline="#334155", width=2)
        sx0, sy0, sx1, sy1 = scene.safe_box
        canvas.create_rectangle(sx0, sy0, sx1, sy1, outline="#94A3B8", width=1, dash=(5, 3))
        canvas.create_text(x0 + 4, y0 - 12, anchor="w", text=f"{selected.upper()}  {scene.u_max-scene.u_min:.1f} × {scene.v_max-scene.v_min:.1f} mm", fill="#334155", font=("Segoe UI", 9, "bold"))
        canvas.create_text(x1, y1 + 16, anchor="e", text=f"{scene.axis_u} →", fill="#64748B")
        canvas.create_text(x0 - 8, y0, anchor="e", text=f"{scene.axis_v} ↑", fill="#64748B")
        if scene.edge_margin > 0:
            canvas.create_text(sx0 + 3, sy0 + 3, anchor="nw", text=f"margines {scene.edge_margin:.1f} mm", fill="#64748B", font=("Segoe UI", 8))

        # A26: prowadnice są czysto wizualne i pochodzą z wyniku SNAP.
        if bool(vars_["wizard2_snap_guides"].get()):
            for guide in _layout_preview_state.get("snap_guides", ()):
                if guide.axis == "u":
                    gx = x0 + (float(guide.value) - scene.u_min) * scene.scale
                    canvas.create_line(gx, sy0, gx, sy1, fill="#7C3AED", width=1, dash=(4, 2))
                    canvas.create_text(gx + 3, sy0 + 3, anchor="nw", text=f"{scene.axis_u} SNAP", fill="#7C3AED", font=("Segoe UI", 7, "bold"))
                elif guide.axis == "v":
                    gy = y1 - (float(guide.value) - scene.v_min) * scene.scale
                    canvas.create_line(sx0, gy, sx1, gy, fill="#7C3AED", width=1, dash=(4, 2))
                    canvas.create_text(sx0 + 3, gy - 3, anchor="sw", text=f"{scene.axis_v} SNAP", fill="#7C3AED", font=("Segoe UI", 7, "bold"))

        for rect in scene.rects:
            # Pozycja wejściowa użytkownika — tylko gdy AUTO naprawdę przesunęło element.
            if rect.moved and rect.preferred_x0 is not None:
                canvas.create_rectangle(
                    rect.preferred_x0, rect.preferred_y0, rect.preferred_x1, rect.preferred_y1,
                    outline="#D97706", width=1, dash=(4, 3)
                )
                canvas.create_line(
                    rect.preferred_center_x, rect.preferred_center_y, rect.center_x, rect.center_y,
                    fill="#D97706", dash=(3, 3), arrow="last"
                )

            bad = (not rect.valid) or bool(rect.issue_kinds)
            if bad:
                fill, outline = "#FEE2E2", "#DC2626"
            elif rect.moved:
                fill, outline = "#DCFCE7", "#16A34A"
            else:
                fill, outline = "#DBEAFE", "#2563EB"
            canvas.create_rectangle(rect.x0, rect.y0, rect.x1, rect.y1, fill=fill, outline=outline, width=2)
            label = rect.label
            if bad:
                label = "! " + label
            canvas.create_text(
                rect.center_x, rect.center_y - 6, text=label, fill="#0F172A",
                font=("Segoe UI", 8, "bold"), width=max(abs(rect.x1 - rect.x0) - 4, 36)
            )
            canvas.create_text(
                rect.center_x, rect.center_y + 9,
                text=f"{scene.axis_u}={rect.u:.1f}  {scene.axis_v}={rect.v:.1f}",
                fill="#475569", font=("Segoe UI", 7)
            )
            item_ident = (rect.key, rect.index)
            selected_ids = _layout_preview_state.get("selected_ids", set())
            if item_ident in selected_ids:
                is_primary = _layout_preview_state.get("selected") == item_ident
                canvas.create_rectangle(
                    rect.x0 - 3, rect.y0 - 3, rect.x1 + 3, rect.y1 + 3,
                    outline="#0F172A" if is_primary else "#7C3AED",
                    width=3 if is_primary else 2, dash=(3, 2)
                )

        # Po zmianie powierzchni nie zostawiamy niewidzialnych zaznaczeń.
        visible_ids = {(r.key, r.index) for r in scene.rects}
        selected_ids = set(_layout_preview_state.get("selected_ids", set())) & visible_ids
        _layout_preview_state["selected_ids"] = selected_ids
        if _layout_preview_state.get("selected") not in selected_ids:
            _layout_preview_state["selected"] = next(iter(selected_ids), None)

        # A33: dynamiczne wymiary są liczone z aktualnej sceny po każdym LIVE
        # przeliczeniu drag. Nie modyfikują planu ani override'ów.
        dimensions = None
        if bool(vars_["wizard2_dynamic_dimensions"].get()) and selected_ids:
            try:
                dimensions = build_dynamic_dimensions(scene, selected_ids)
            except Exception:
                dimensions = None
        _layout_preview_state["dimensions"] = dimensions

        if dimensions is not None:
            for mark in dimensions.marks:
                mx0, my0 = local_to_canvas(scene, mark.u0, mark.v0)
                mx1, my1 = local_to_canvas(scene, mark.u1, mark.v1)
                bad_dim = (mark.kind == "edge" and mark.value < -1e-9) or (
                    mark.kind == "peer" and mark.value < scene.collision_margin - 1e-9
                )
                dim_color = "#DC2626" if bad_dim else ("#7C3AED" if mark.kind == "peer" else "#0F766E")
                # Przy bardzo krótkim wymiarze Tk potrafi nałożyć groty; linia
                # pozostaje jednak czytelna, a wartość jest zawsze w etykiecie.
                canvas.create_line(mx0, my0, mx1, my1, fill=dim_color, width=1, arrow="both")
                tx = (mx0 + mx1) / 2.0
                ty = (my0 + my1) / 2.0
                if mark.axis == "u":
                    ty -= 8
                else:
                    tx += 8
                text_id = canvas.create_text(
                    tx, ty, text=mark.label, fill=dim_color,
                    font=("Segoe UI", 7, "bold"),
                    anchor="s" if mark.axis == "u" else "w",
                )
                try:
                    bb = canvas.bbox(text_id)
                    if bb:
                        bg = canvas.create_rectangle(
                            bb[0] - 2, bb[1] - 1, bb[2] + 2, bb[3] + 1,
                            fill="#FFFFFF", outline="",
                        )
                        canvas.tag_lower(bg, text_id)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            layout_preview_dimension_var.set(dimension_summary(dimensions, scene.axis_u, scene.axis_v))
        else:
            layout_preview_dimension_var.set("")

        moved_count = sum(1 for r in scene.rects if r.moved and r.valid)
        bad_count = sum(1 for r in scene.rects if (not r.valid) or r.issue_kinds)
        mode = "AUTO" if bool(plan.get("auto_place")) else "RĘCZNIE"
        selected_id = _layout_preview_state.get("selected")
        selected_rect = next((r for r in scene.rects if (r.key, r.index) == selected_id), None)
        selection_text = ""
        if len(selected_ids) > 1:
            manual_count = sum(1 for ident in selected_ids if ident in layout_manual_overrides)
            manual = f" • ręcznie {manual_count}" if manual_count else ""
            selection_text = f" | wybrano: {len(selected_ids)}{manual}"
        elif selected_rect is not None:
            manual = " • ręcznie" if selected_id in layout_manual_overrides else ""
            selection_text = f" | wybrano: {selected_rect.label}{manual}"
        layout_preview_status_var.set(
            f"{mode} | elementy {len(scene.rects)} | przesunięte {moved_count} | problemy {bad_count}{selection_text}"
        )
        for _btn in layout_align_buttons:
            _btn.configure(state="normal" if len(selected_ids) >= 2 else "disabled")
        for _btn in layout_distribute_buttons:
            _btn.configure(state="normal" if len(selected_ids) >= 3 else "disabled")
        if scene.issue_messages:
            first = scene.issue_messages[0]
            more = len(scene.issue_messages) - 1
            layout_preview_issue_var.set(first + (f"  (+{more})" if more > 0 else ""))
        else:
            layout_preview_issue_var.set("")


    def _layout_preview_hit_test(x, y):
        scene = _layout_preview_state.get("scene")
        if scene is None:
            return None
        for rect in reversed(scene.rects):
            if rect.x0 <= float(x) <= rect.x1 and rect.y0 <= float(y) <= rect.y1:
                return rect
        return None

    def _layout_drag_snap(value, step=0.5):
        step = max(float(step), 0.01)
        return round(float(value) / step) * step

    def _set_layout_overrides(overrides, *, live=False):
        """Zapisuje wiele override'ów atomowo i uruchamia planer tylko raz."""
        changed = False
        for item_id, value in dict(overrides or {}).items():
            key, index = item_id
            surface, u, v = value
            layout_manual_overrides[(str(key), int(index))] = (str(surface), float(u), float(v))
            changed = True
        if not changed:
            return
        _invalidate_layout_plan()
        try:
            plan = current_layout_plan(force=True)
            _draw_layout_preview(plan)
        except Exception as exc:
            layout_preview_issue_var.set(f"Błąd przeliczenia pozycji: {exc}")
            return
        if not live:
            update_summary()

    def _set_layout_override(item_id, surface, u, v, *, live=False):
        _set_layout_overrides({item_id: (surface, u, v)}, live=live)

    def _selected_layout_rects():
        scene = _layout_preview_state.get("scene")
        if scene is None:
            return []
        selected_ids = set(_layout_preview_state.get("selected_ids", set()))
        return [r for r in scene.rects if (r.key, r.index) in selected_ids]

    def _clear_layout_preview_selection():
        _layout_preview_state["selected"] = None
        _layout_preview_state["selected_ids"] = set()
        _layout_preview_state["dragging"] = False
        _layout_preview_state["snap_guides"] = ()
        _draw_layout_preview()
        try:
            layout_preview_canvas.focus_set()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _select_all_layout_preview():
        scene = _layout_preview_state.get("scene")
        if scene is None:
            return
        ids = {(r.key, r.index) for r in scene.rects}
        _layout_preview_state["selected_ids"] = ids
        _layout_preview_state["selected"] = next(iter(ids), None)
        _draw_layout_preview()
        try:
            layout_preview_canvas.focus_set()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _reset_selected_layout_override():
        selected_ids = set(_layout_preview_state.get("selected_ids", set()))
        if not selected_ids:
            return
        changed = False
        for item_id in selected_ids:
            if item_id in layout_manual_overrides:
                layout_manual_overrides.pop(item_id, None)
                changed = True
        if not changed:
            return
        _invalidate_layout_plan()
        update_summary()
        try:
            layout_preview_canvas.focus_set()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _reset_all_layout_overrides():
        if not layout_manual_overrides:
            return
        layout_manual_overrides.clear()
        _invalidate_layout_plan()
        update_summary()
        try:
            layout_preview_canvas.focus_set()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _apply_layout_group_operation(kind, mode):
        rects = _selected_layout_rects()
        scene = _layout_preview_state.get("scene")
        if scene is None:
            return
        try:
            if kind == "align":
                positions = align_positions(rects, mode)
            elif kind == "distribute":
                plan = _layout_preview_state.get("plan") or current_layout_plan()
                positions = distribute_positions(
                    rects, mode, scene=scene,
                    min_gap=float(plan.get("collision_margin", 0.0) or 0.0),
                )
            else:
                raise ValueError(f"Nieznana operacja grupy: {kind}")
        except ValueError as exc:
            layout_preview_issue_var.set(str(exc))
            return

        by_id = {(r.key, r.index): r for r in rects}
        overrides = {
            ident: (by_id[ident].surface, u, v)
            for ident, (u, v) in positions.items() if ident in by_id
        }
        _set_layout_overrides(overrides, live=False)
        try:
            layout_preview_canvas.focus_set()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _on_layout_preview_press(event):
        rect = _layout_preview_hit_test(event.x, event.y)
        try:
            layout_preview_canvas.focus_set()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        ctrl = bool(int(getattr(event, "state", 0)) & 0x0004)
        selected_ids = set(_layout_preview_state.get("selected_ids", set()))

        if rect is None:
            if not ctrl:
                _layout_preview_state["selected"] = None
                _layout_preview_state["selected_ids"] = set()
            _layout_preview_state["dragging"] = False
            _draw_layout_preview()
            return "break"

        item_id = (rect.key, rect.index)
        if ctrl:
            # Ctrl+klik przełącza członkostwo bez przypadkowego startu drag po
            # odznaczeniu elementu.
            if item_id in selected_ids:
                selected_ids.remove(item_id)
                _layout_preview_state["selected_ids"] = selected_ids
                _layout_preview_state["selected"] = next(iter(selected_ids), None)
                _layout_preview_state["dragging"] = False
                _draw_layout_preview()
                return "break"
            selected_ids.add(item_id)
        elif item_id not in selected_ids:
            selected_ids = {item_id}

        _layout_preview_state["selected_ids"] = selected_ids
        _layout_preview_state["selected"] = item_id
        scene = _layout_preview_state.get("scene")
        pu, pv = canvas_to_local(scene, event.x, event.y, clamp=True)
        selected_rects = [r for r in scene.rects if (r.key, r.index) in selected_ids]
        other_rects = [r for r in scene.rects if (r.key, r.index) not in selected_ids]
        _layout_preview_state["drag_anchor"] = (pu, pv)
        _layout_preview_state["drag_origins"] = {
            (r.key, r.index): (r.surface, float(r.u), float(r.v)) for r in selected_rects
        }
        _layout_preview_state["drag_selected_rects"] = tuple(selected_rects)
        _layout_preview_state["drag_other_rects"] = tuple(other_rects)
        _layout_preview_state["drag_scene"] = scene
        _layout_preview_state["snap_guides"] = ()
        _layout_preview_state["dragging"] = True
        _draw_layout_preview()
        return "break"

    def _on_layout_preview_motion(event):
        if not _layout_preview_state.get("dragging"):
            return
        scene = _layout_preview_state.get("scene")
        origins = dict(_layout_preview_state.get("drag_origins", {}))
        if scene is None or not origins:
            return
        pu, pv = canvas_to_local(scene, event.x, event.y, clamp=True)
        anchor_u, anchor_v = _layout_preview_state.get("drag_anchor", (pu, pv))
        # Raster dotyczy wektora grupy, dzięki czemu wzajemne odległości nie
        # zmieniają się nawet przy różnych rozmiarach elementów.
        du = _layout_drag_snap(pu - anchor_u, 0.5)
        dv = _layout_drag_snap(pv - anchor_v, 0.5)

        # A26: SNAP pracuje na snapshotach z początku drag, nie na kolejnych
        # wynikach LIVE planera. Dzięki temu korekta nie kumuluje się w czasie.
        _layout_preview_state["snap_guides"] = ()
        if bool(vars_["wizard2_snap_enabled"].get()):
            try:
                snap_result = snap_translation(
                    _layout_preview_state.get("drag_selected_rects", ()),
                    _layout_preview_state.get("drag_other_rects", ()),
                    _layout_preview_state.get("drag_scene") or scene,
                    du, dv,
                    tolerance=max(parse_mm("wizard2_snap_tolerance", 1.0), 0.0),
                    gap=max(parse_mm("wizard2_collision_margin", 2.0), 0.0),
                )
                du, dv = snap_result.du, snap_result.dv
                _layout_preview_state["snap_guides"] = snap_result.guides
            except Exception:
                # SNAP jest pomocą edycyjną — jego awaria nie może blokować
                # normalnego przeciągania ani planera kolizji.
                _layout_preview_state["snap_guides"] = ()

        overrides = {
            ident: (surface, round(u + du, 3), round(v + dv, 3))
            for ident, (surface, u, v) in origins.items()
        }
        _set_layout_overrides(overrides, live=True)
        return "break"

    def _on_layout_preview_release(event):
        if not _layout_preview_state.get("dragging"):
            return
        _layout_preview_state["dragging"] = False
        _layout_preview_state["drag_origins"] = {}
        _layout_preview_state["drag_selected_rects"] = ()
        _layout_preview_state["drag_other_rects"] = ()
        _layout_preview_state["drag_scene"] = None
        _layout_preview_state["snap_guides"] = ()
        # Canvas i kolizje były przeliczane na żywo; cięższy opis tekstowy
        # podsumowania aktualizujemy dopiero po puszczeniu myszy.
        update_summary()
        return "break"

    def _on_layout_preview_key(event):
        rects = _selected_layout_rects()
        if not rects:
            return
        step = 0.1 if (int(getattr(event, "state", 0)) & 0x0001) else 1.0
        du = dv = 0.0
        if event.keysym == "Left":
            du = -step
        elif event.keysym == "Right":
            du = step
        elif event.keysym == "Up":
            dv = step
        elif event.keysym == "Down":
            dv = -step
        else:
            return
        positions = translate_positions(rects, du, dv)
        by_id = {(r.key, r.index): r for r in rects}
        overrides = {
            ident: (by_id[ident].surface, u, v)
            for ident, (u, v) in positions.items() if ident in by_id
        }
        _set_layout_overrides(overrides, live=False)
        return "break"

    def _clear_layout_overrides_for_feature(feature_key, *_args):
        keys = [item_id for item_id in layout_manual_overrides if item_id[0] == str(feature_key)]
        if not keys:
            return
        for item_id in keys:
            layout_manual_overrides.pop(item_id, None)
        selected_ids = set(_layout_preview_state.get("selected_ids", set()))
        selected_ids.difference_update(keys)
        _layout_preview_state["selected_ids"] = selected_ids
        if _layout_preview_state.get("selected") in keys:
            _layout_preview_state["selected"] = next(iter(selected_ids), None)
        _invalidate_layout_plan()
        # Zmiana pola formularza oznacza świadomą zmianę pozycji bazowej.
        # Odświeżamy po zakończeniu bieżącej serii trace'ów Tk.
        try:
            win.after_idle(update_summary)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def current_universal_theme_selection():
        """A47: jeden kontrakt wyboru motywu dla walidacji, podsumowania i tworzenia."""
        surfaces = [
            wall for wall, key in (
                ("lid", "universal_theme_lid_wizard"),
                ("front", "universal_theme_front_wizard"),
                ("back", "universal_theme_back_wizard"),
                ("left", "universal_theme_left_wizard"),
                ("right", "universal_theme_right_wizard"),
                ("bottom", "universal_theme_bottom_wizard"),
            )
            if bool(vars_[key].get())
        ]
        return normalize_enclosure_theme_selection({
            "enabled": bool(vars_["universal_theme_enabled_wizard"].get()),
            "theme": str(vars_["universal_theme_name_wizard"].get() or ""),
            "variant": str(vars_["universal_theme_variant_wizard"].get() or ""),
            "surfaces": surfaces,
        })

    def current_universal_theme_summary():
        selection = current_universal_theme_selection()
        if not selection["enabled"]:
            # A46 może wystąpić tylko w starej migawce Kreatora.
            legacy = normalize_riveted_crate_selection({key: var.get() for key, var in vars_.items()})
            if legacy.get("enabled"):
                return "Motyw obudowy: migracja starszego " + riveted_crate_summary({key: var.get() for key, var in vars_.items()})
            return "Motyw obudowy: WYŁ."
        return "Motyw obudowy: " + enclosure_theme_summary(selection)

    def validate_wizard_values():
        """Sprawdza dane z kreatora przed nadpisaniem projektu."""
        checks = [
            ("board_w", "Szerokość PCB X", 5.0, 500.0),
            ("board_l", "Długość PCB Y", 5.0, 500.0),
            ("board_th", "Grubość PCB", 0.2, 10.0),
            ("board_h", "Wysokość elementów na PCB", 1.0, 250.0),
            ("side_margin", "Margines boczny PCB", 0.0, 100.0),
            ("top_margin", "Zapas nad PCB/elementami", 0.0, 150.0),
            ("bottom_margin", "Grubość podstawy / bottom", 1.0, 80.0),
            ("pcb_under_h", "Elementy pod PCB", 0.0, 80.0),
            ("display_module_depth_wizard", "Głębokość modułu TFT/OLED", 0.5, 50.0),
            ("display_inside_clearance_wizard", "Luz pod modułem TFT/OLED", 0.0, 30.0),
            ("tilting_display_angle_wizard", "Kąt ruchomego ekranu", 0.0, 120.0),
            ("tilting_display_window_w_wizard", "Ruchomy ekran — okno W", 12.0, 90.0),
            ("tilting_display_window_h_wizard", "Ruchomy ekran — okno H", 8.0, 60.0),
            ("tilting_display_panel_margin_wizard", "Ruchomy ekran — margines panelu", 2.0, 16.0),
            ("tilting_display_panel_thickness_wizard", "Ruchomy ekran — grubość panelu", 0.8, 8.0),
            ("tilting_display_support_width_wizard", "Ruchomy ekran — szerokość wspornika", 1.5, 12.0),
            ("tilting_display_cable_slot_w_wizard", "Ruchomy ekran — szczelina kabla W", 2.0, 18.0),
            ("tilting_display_cable_slot_h_wizard", "Ruchomy ekran — szczelina kabla H", 0.8, 6.0),
            ("tilting_display_hinge_pin_d_wizard", "Ruchomy ekran — oś zawiasu Ø", 1.0, 6.0),
            ("tilting_display_hinge_clearance_wizard", "Ruchomy ekran — luz osi", 0.05, 0.8),
            ("tilting_display_mount_hole_d_wizard", "Ruchomy ekran — otwór mocujący Ø", 1.6, 5.0),
            ("tilting_display_retainer_thickness_wizard", "TFT docisk — grubość", 1.0, 4.0),
            ("tilting_display_retainer_screw_d_wizard", "TFT docisk — śruba Ø", 1.2, 3.5),
            ("tilting_display_retainer_clearance_wizard", "TFT docisk — luz śruby", 0.1, 0.8),
            ("tilting_display_retainer_overlap_wizard", "TFT docisk — zakładka PCB", 0.8, 4.0),
            ("tilting_display_pcb_clearance_wizard", "TFT — luz kieszeni PCB", 0.1, 0.8),
            ("tilting_display_locator_clearance_wizard", "TFT — luz prowadników PCB", 0.05, 0.8),
            ("tilting_display_lid_flush_gap_wizard", "TFT — szczelina klapka/LID", 0.15, 0.8),
            ("tilting_display_hinge_motion_clearance_wizard", "TFT — luz ruchu zawiasu", 0.15, 0.9),
            ("battery_lipo_w_wizard", "LiPo X wymiar", 1.0, 300.0),
            ("battery_lipo_l_wizard", "LiPo Y wymiar", 1.0, 300.0),
            ("battery_lipo_h_wizard", "LiPo grubość Z", 0.5, 50.0),
            ("battery_lipo_clearance_wizard", "Luz nad LiPo", 0.0, 20.0),
            ("battery_lipo_x_wizard", "LiPo pozycja X", -300.0, 300.0),
            ("battery_lipo_y_wizard", "LiPo pozycja Y", -300.0, 300.0),
            ("battery_lipo_tray_wall_wizard", "Ramka LiPo ścianka", 0.4, 10.0),
            ("battery_lipo_tray_h_wizard", "Ramka LiPo wysokość", 0.4, 10.0),
            ("battery_lipo_tray_gap_wizard", "Ramka LiPo luz", 0.0, 10.0),
            ("battery_lipo_pocket_wall_wizard", "Wnęka ścianka", 0.8, 20.0),
            ("battery_lipo_pocket_h_wizard", "Wnęka wysokość", 1.0, 60.0),
            ("battery_lipo_pocket_gap_wizard", "Wnęka luz", 0.0, 20.0),
            ("battery_lipo_pocket_wire_hole_d_wizard", "Wnęka otwór przewodu D", 0.8, 20.0),
            ("battery_lipo_pocket_wire_hole_spacing_wizard", "Wnęka rozstaw otworów", 0.0, 60.0),
            ("front_connector_overhang", "DB9/front wystaje poza PCB", 0.0, 80.0),
            ("back_connector_overhang", "USB/back wystaje poza PCB", 0.0, 80.0),
            ("front_connector_target_gap", "Luz DB9 do FRONT", 0.2, 20.0),
            ("back_connector_target_gap", "Luz USB do BACK", 0.2, 20.0),
            ("pcb_y_offset", "PCB Y offset", -100.0, 100.0),
            ("thin_back_panel_th", "Grubość cienkiego panelu", 0.6, 5.0),
            ("panel_clearance_wizard", "Luz montażowy panelu", 0.0, 3.0),
            ("wall", "Ścianka wspólna", 1.2, 20.0),
            ("wall_front_wizard", "Ścianka FRONT", 1.2, 20.0),
            ("wall_back_wizard", "Ścianka BACK", 1.2, 20.0),
            ("wall_left_wizard", "Ścianka LEFT", 1.2, 20.0),
            ("wall_right_wizard", "Ścianka RIGHT", 1.2, 20.0),
            ("corner_r", "Promień narożników", 0.0, 100.0),
            ("post_h", "Wysokość słupków PCB", 0.0, 100.0),
            ("post_d", "Średnica słupków PCB", 2.0, 40.0),
            ("post_offset", "Odsunięcie słupków", 0.0, 150.0),
            ("lid_rim_inset_wizard", "Wsunięcie rantu pokrywki", 0.1, 50.0),
            ("wizard2_collision_margin", "Planer 2.0 — odstęp elementów", 0.0, 30.0),
            ("wizard2_edge_margin", "Planer 2.0 — margines od krawędzi", 0.0, 30.0),
            ("wizard2_snap_tolerance", "SNAP 2.0 — zasięg przyciągania", 0.0, 20.0),
        ]
        errors = []
        for key, label, min_v, max_v in checks:
            raw = str(vars_[key].get()).strip().replace(",", ".")
            try:
                value = float(raw)
            except Exception:
                errors.append(f"{label}: wpisz liczbę w mm.")
                continue
            if not math.isfinite(value):
                errors.append(f"{label}: wpisz skończoną liczbę w mm.")
            elif value < min_v or value > max_v:
                errors.append(f"{label}: {value:g} mm poza zakresem {min_v:g}–{max_v:g} mm.")
        # FIX251Q: wolny środek ramki FRONT/BACK może być liczbą albo 'auto'.
        for key, label in [
            ("front_panel_center_relief_w", "Wolny środek FRONT W"),
            ("back_panel_center_relief_w", "Wolny środek BACK W"),
        ]:
            raw = str(vars_[key].get()).strip().lower().replace(",", ".")
            if raw in ("", "auto"):
                continue
            try:
                value = float(raw)
                if not math.isfinite(value):
                    errors.append(f"{label}: wpisz skończoną liczbę w mm.")
                elif value < 0 or value > 500:
                    errors.append(f"{label}: {value:g} mm poza zakresem 0–500 mm.")
            except Exception:
                errors.append(f"{label}: wpisz liczbę w mm albo 'auto'.")

        if errors:
            messagebox.showwarning(
                "Kreator 2.0 - sprawdź dane",
                "Popraw wartości:\n\n" + "\n".join(errors),
                parent=win,
            )
            return None
        v = computed_values()
        _theme_keys = ("theme_lid", "theme_front", "theme_back", "theme_left", "theme_right")
        if any(bool(vars_[key].get()) for key in _theme_keys):
            if "Okrągła" in str(vars_["project_type"].get()):
                errors.append("Zestawy motywu całej obudowy A38 są przeznaczone dla obudowy prostokątnej; wyłącz LID/FRONT/BACK/LEFT/RIGHT zestawu albo wybierz obudowę prostokątną.")
            _theme_name = str(vars_["theme_kit_name_wizard"].get() or DEFAULT_CASE_THEME_KIT)
            _components = case_theme_kit_components(_theme_name, service=wizard2_preset_service)
            _needed_roles = set()
            if bool(vars_["theme_lid"].get()): _needed_roles.add("lid")
            if bool(vars_["theme_front"].get()): _needed_roles.add("front")
            if bool(vars_["theme_back"].get()): _needed_roles.add("back")
            if bool(vars_["theme_left"].get()) or bool(vars_["theme_right"].get()): _needed_roles.add("side")
            _missing = sorted(_needed_roles - set(_components))
            if _missing:
                errors.append(f"Zestaw motywu {_theme_name}: brak kompatybilnych ról {', '.join(role.upper() for role in _missing)} w aktywnej bibliotece.")
        # A47: nadrzędny motyw całej obudowy. Walidujemy jeden wspólny kontrakt
        # niezależnie od tego, czy backendem jest WOOD HI-FI czy dawny A44.
        _universal = current_universal_theme_selection()
        if _universal["enabled"]:
            if "Okrągła" in str(vars_["project_type"].get()):
                errors.append(f"Motyw {_universal['theme']} jest obecnie przeznaczony dla obudowy prostokątnej.")
            if not _universal["surfaces"]:
                errors.append("Motyw obudowy: wybierz co najmniej jedną powierzchnię.")
            if _universal["backend"] == "riveted_a44":
                _target_body = any(w in {"front", "back", "left", "right", "bottom"} for w in _universal["surfaces"])
                if _target_body and parse_mm("corner_r", 5.0) < 0.6:
                    errors.append("RIVETED CRATE: EDGE ARMOR BODY wymaga promienia narożników R >= 0,6 mm.")
        else:
            # A46 legacy: starsze migawki pozostają edytowalne bez utraty stylu.
            _riveted = normalize_riveted_crate_selection({key: var.get() for key, var in vars_.items()})
            if _riveted["enabled"]:
                if "Okrągła" in str(vars_["project_type"].get()):
                    errors.append("RIVETED CRATE A46 (legacy) jest przeznaczony dla obudowy prostokątnej.")
                if not any(_riveted["components"].values()):
                    errors.append("RIVETED CRATE A46 (legacy): włącz co najmniej Skórę A41, Okucia A42 albo Seam A43.")
                if not _riveted["walls"]:
                    errors.append("RIVETED CRATE A46 (legacy): wybierz co najmniej jedną powierzchnię.")
                if _riveted["components"].get("edge") and _riveted["target_body"] and parse_mm("corner_r", 5.0) < 0.6:
                    errors.append("RIVETED CRATE A46 (legacy): EDGE ARMOR BODY wymaga promienia narożników R >= 0,6 mm.")
        if v["case_w"] <= 0 or v["case_l"] <= 0 or v["case_h"] <= 0:
            errors.append("Wymiary obudowy muszą być większe od zera.")
        if parse_mm("post_offset", 8) * 2 >= min(v["case_w"], v["case_l"]):
            errors.append("Odsunięcie słupków jest za duże względem obudowy.")
        # FIX250E: pozycje mogą być liczbą albo słowem 'środek'.
        for key, label in [
            ("usb_c_x", "USB-C X"), ("usb_c_z", "USB-C Z"),
            ("micro_usb_x", "Micro USB X"), ("micro_usb_z", "Micro USB Z"),
            ("switch_x", "Przełącznik X"), ("switch_z", "Przełącznik Z"),
            ("power_x", "DC X"), ("power_z", "DC Z"),
            ("ethernet_x", "RJ45 X"), ("ethernet_z", "RJ45 Z"),
            ("db9_x", "DB9 X"), ("db9_z", "DB9 Z"),
            ("cable_x", "Przewód X"), ("cable_z", "Przewód Z"),
            ("led_x", "LED X"), ("led_y", "LED Y"),
            ("button_x", "Przycisk X"), ("button_y", "Przycisk Y"),
            ("oled_x", "OLED X"), ("oled_y", "OLED Y"),
            ("text_label_x", "Napis X"), ("text_label_y", "Napis Y"),
            ("front_panel_x_wizard", "Panel FRONT X"), ("front_panel_z_wizard", "Panel FRONT Z"),
            ("back_panel_x_wizard", "Panel BACK X"), ("back_panel_z_wizard", "Panel BACK Z"),
        ]:
            raw = str(vars_[key].get()).strip().lower().replace(",", ".")
            if raw in ("", "środek", "srodek", "center", "centre", "auto"):
                continue
            try:
                float(raw)
            except Exception:
                errors.append(f"{label}: wpisz liczbę w mm albo słowo 'środek'.")
        for key, label in [
            ("front_panel_w_wizard", "Panel FRONT W"), ("front_panel_h_wizard", "Panel FRONT H"),
            ("back_panel_w_wizard", "Panel BACK W"), ("back_panel_h_wizard", "Panel BACK H"),
        ]:
            raw = str(vars_[key].get()).strip().lower().replace(",", ".")
            if raw in ("", "auto", "środek", "srodek", "center", "centre"):
                continue
            try:
                value = float(raw)
                if value <= 0:
                    errors.append(f"{label}: wymiar musi być większy od zera albo 'auto'.")
            except Exception:
                errors.append(f"{label}: wpisz liczbę w mm albo 'auto'.")
        if vars_["text_label"].get() and not (vars_["text_label_text"].get().strip() or vars_["title"].get().strip()):
            errors.append("Treść napisu: wpisz tekst albo nazwę projektu.")
        for key, label in [
            ("panel_press_tab_count_wizard", "Wypustki liczba"),
            ("panel_press_tab_w_wizard", "Wypustka W"),
            ("panel_press_tab_h_wizard", "Wypustka H"),
            ("panel_press_tab_depth_wizard", "Wypustka głębokość"),
            ("panel_press_tab_clearance_wizard", "Luz gniazda wypustki panelu"),
        ]:
            try:
                val = float(str(vars_[key].get()).replace(",", "."))
                if key == "panel_press_tab_count_wizard":
                    if val < 0:
                        errors.append(f"{label}: wartość nie może być ujemna. Wpisz 0, 2 albo 4.")
                elif key != "panel_press_tab_clearance_wizard" and val <= 0:
                    errors.append(f"{label}: wartość musi być większa od zera.")
                if key == "panel_press_tab_clearance_wizard" and val < 0:
                    errors.append(f"{label}: wartość nie może być ujemna.")
            except Exception:
                errors.append(f"{label}: wpisz liczbę.")

        # FIX256B: osobna walidacja pól LiPo. W FIX256A te klucze przypadkowo
        # trafiły do krotki walidacji wypustek i powodowały "too many values to unpack".
        if bool(vars_.get("battery_lipo_enabled_wizard", tk.BooleanVar(value=False)).get()):
            for key, label in [
                ("battery_lipo_w_wizard", "LiPo X wymiar"),
                ("battery_lipo_l_wizard", "LiPo Y wymiar"),
                ("battery_lipo_h_wizard", "LiPo grubość Z"),
                ("battery_lipo_clearance_wizard", "Luz nad LiPo"),
                ("battery_lipo_x_wizard", "LiPo pozycja X"),
                ("battery_lipo_y_wizard", "LiPo pozycja Y"),
                ("battery_lipo_pocket_wall_wizard", "Wnęka ścianka"),
                ("battery_lipo_pocket_h_wizard", "Wnęka wysokość"),
                ("battery_lipo_pocket_gap_wizard", "Wnęka luz"),
                ("battery_lipo_pocket_wire_hole_d_wizard", "Wnęka otwór przewodu D"),
                ("battery_lipo_pocket_wire_hole_spacing_wizard", "Wnęka rozstaw otworów"),
            ]:
                try:
                    val = float(str(vars_[key].get()).replace(",", "."))
                    if key in ["battery_lipo_w_wizard", "battery_lipo_l_wizard", "battery_lipo_h_wizard", "battery_lipo_pocket_wall_wizard", "battery_lipo_pocket_h_wizard", "battery_lipo_pocket_wire_hole_d_wizard"] and val <= 0:
                        errors.append(f"{label}: wartość musi być większa od zera.")
                    if key in ["battery_lipo_clearance_wizard", "battery_lipo_pocket_gap_wizard", "battery_lipo_pocket_wire_hole_spacing_wizard"] and val < 0:
                        errors.append(f"{label}: wartość nie może być ujemna.")
                except Exception:
                    errors.append(f"{label}: wpisz liczbę.")
        # W1746B3Z1A22: dopiero po poprawnej walidacji liczb uruchamiamy pełny
        # A34R1: preflight panelu wsuwanego używa dokładnie tej samej semantyki Z
        # co główny CaseLab. Panel Z = środek, kieszeń Z = dolny start.
        for _prefix, _label in (("front", "Panel FRONT"), ("back", "Panel BACK")):
            if bool(vars_[f"{_prefix}_panel"].get()) and vars_[f"{_prefix}_panel_mount"].get() == "wsuwany od góry":
                try:
                    _z, _h, _panel_bottom, _panel_top, _safe_bottom, _safe_top, _mode = _wizard_panel_metrics(_prefix)
                    errors.extend(slide_panel_vertical_issues(
                        _z, _h, safe_bottom_z=_safe_bottom, safe_top_z=_safe_top, label=_label
                    ))
                except Exception as _panel_preflight_error:
                    errors.append(f"{_label}: błąd kontroli kieszeni: {_panel_preflight_error}")

        # plan kolizji. Jeżeli nie ma bezpiecznego rozwiązania, projekt nie jest
        # tworzony — użytkownik dostaje konkretną powierzchnię i element.
        if not errors:
            try:
                layout_plan = current_layout_plan(v, force=True)
                hard = list(layout_plan.get("hard_issues", ()))
                if hard:
                    for issue in hard[:10]:
                        errors.append(f"Planer 2.0: {issue.message}")
                    if len(hard) > 10:
                        errors.append(f"Planer 2.0: dodatkowych problemów: {len(hard) - 10}.")
            except Exception as layout_error:
                errors.append(f"Planer 2.0: błąd analizy rozmieszczenia: {layout_error}")
        if errors:
            messagebox.showwarning("Kreator 2.0 — sprawdź dane", "Popraw wartości:\n\n" + "\n".join(errors), parent=win)
            return None
        return v

    def auto_slide_post_values(v):
        """FIX250K: dobiera słupki ze szczeliną do PCB wsuwanej FRONT -> BACK.

        FIX250J liczył tylko post_offset i przez to słupki nadal pracowały w trybie
        „auto narożniki”. Dla płytki wsuwanej to było błędne: środki słupków
        potrafiły wypaść poza obrysem PCB.

        Teraz automat liczy ręczne XY bezpośrednio z wymiaru PCB:
        - BL/BR są słupkami ze szczeliną przy BACK, z nacięciem otwartym do FRONT,
        - FL/FR są normalnymi przednimi ogranicznikami/podporami poza przednią krawędzią PCB,
        - post_h/body_post_h oznacza realny prześwit nad wewnętrzną powierzchnią dna,
        - FIX250N: głębokość szczeliny liczy się automatycznie od średnicy słupka.
        """
        post_d = parse_mm("post_d", 7)
        mat = vars_["material"].get()
        print_margin = {"PLA": 0.5, "PETG": 0.7, "ABS/ASA": 0.9}.get(mat, 0.7)
        under_h = max(float(v.get("under_h", 0.0) or 0.0), 0.0)
        slide_post_h = max(under_h + print_margin, 2.5)
        slot_h = max(v["board_th"] + v["clearance"] * 2.0, v["board_th"] + 0.5, 1.8)

        # FIX250N:
        # Głębokość szczeliny PCB liczona jest automatycznie od średnicy słupka.
        # Poprzednie minimum 4.5 mm było za duże dla małych słupków i potrafiło
        # wycinać prawie cały walec. Przyjmujemy ok. 60% średnicy: nacięcie
        # wchodzi trochę za środek słupka, ale zostawia tylną ściankę materiału.
        slot_depth = min(max(post_d * 0.60, 1.2), post_d * 0.72)

        # Szerokość wycięcia też pozostaje proporcjonalna do średnicy, aby po zmianie
        # średnicy słupka „kapturek” i nacięcie nie rozjeżdżały się wizualnie.
        slot_w = max(post_d * 1.35, post_d + 2.0)

        # Ręczne pozycje liczymy w układzie środka obudowy, ale względem przesuniętej PCB.
        # FIX250O: pcb_y_offset przesuwa PCB i wszystkie słupki razem w osi FRONT-BACK.
        pcb_y_offset = float(v.get("pcb_y_offset", 0.0) or 0.0)
        # X: słupek nachodzi od wewnątrz na narożnik PCB, więc krawędź walca
        # wypada w pobliżu krawędzi płytki zamiast poza nią.
        x_abs = max(v["board_w"] / 2.0 - post_d / 2.0, post_d / 2.0)

        # BACK: szczelina w słupku jest wycinana od strony Y-, czyli od FRONT.
        # Ustawiamy środek tak, aby tylna krawędź PCB przechodziła przez środek
        # głębokości szczeliny.
        back_y = pcb_y_offset + v["board_l"] / 2.0 + post_d / 2.0 - slot_depth / 2.0

        # FRONT: przednie słupki bez szczeliny ustawiamy przed płytką jako ograniczniki.
        front_stop_gap = max(v["clearance"] * 2.0, 0.6)
        front_y = pcb_y_offset - v["board_l"] / 2.0 - post_d / 2.0 - front_stop_gap

        # Bezpieczne ograniczenie do wnętrza obudowy.
        inner_x = max(v["case_w"] / 2.0 - max(v.get("wall_left", v["wall"]), v.get("wall_right", v["wall"])) - post_d / 2.0 - 0.4, post_d / 2.0)
        inner_y = max(v["case_l"] / 2.0 - max(v.get("wall_front", v["wall"]), v.get("wall_back", v["wall"])) - post_d / 2.0 - 0.4, post_d / 2.0)
        x_abs = min(x_abs, inner_x)
        back_y = min(max(back_y, -inner_y), inner_y)
        front_y = min(max(front_y, -inner_y), inner_y)

        # Dla zgodności z istniejącymi polami zostawiamy też post_offset;
        # w trybie wsuwanym używane są jednak ręczne XY.
        # FIX250L: główna walidacja projektu wymaga wartości > 0, więc nie wolno
        # zostawić 0.0 nawet wtedy, gdy ręczne XY faktycznie steruje słupkami.
        pseudo_offset = max(min(v["case_w"], v["case_l"]) / 2.0 - max(x_abs, abs(back_y)), 0.5)
        post_xy = {
            "fl": (-x_abs, front_y),
            "fr": ( x_abs, front_y),
            "bl": (-x_abs, back_y),
            "br": ( x_abs, back_y),
        }
        return slide_post_h, pseudo_offset, slot_h, slot_depth, slot_w, post_xy

    def auto_pcb_hole_post_values(v):
        """FIX254G: pozycje słupków z otworami liczone pod PCB w kreatorze.

        Gdy aktywny jest panel FRONT/BACK w trybie "wpuszczany od przodu",
        słupki są dosuwane do odpowiednich ścian i lekko wtapiane.
        """
        post_d = parse_mm("post_d", 7)
        margin = parse_mm("pcb_post_edge_margin", 5)
        pcb_y_offset = float(v.get("pcb_y_offset", 0.0) or 0.0)
        x_margin = min(max(margin, post_d / 2.0), max(v["board_w"] / 2.0 - post_d / 2.0, post_d / 2.0))
        y_margin = min(max(margin, post_d / 2.0), max(v["board_l"] / 2.0 - post_d / 2.0, post_d / 2.0))
        x_abs = max(v["board_w"] / 2.0 - x_margin, post_d / 2.0)
        y_abs = max(v["board_l"] / 2.0 - y_margin, post_d / 2.0)
        inner_x = max(v["case_w"] / 2.0 - max(v.get("wall_left", v["wall"]), v.get("wall_right", v["wall"])) - post_d / 2.0 - 0.4, post_d / 2.0)
        inner_y = max(v["case_l"] / 2.0 - max(v.get("wall_front", v["wall"]), v.get("wall_back", v["wall"])) - post_d / 2.0 - 0.4, post_d / 2.0)
        x_abs = min(x_abs, inner_x)
        y_abs = min(y_abs, inner_y)

        left_x = -x_abs
        right_x = x_abs
        front_y = pcb_y_offset - y_abs
        back_y = pcb_y_offset + y_abs

        front_recessed = bool(v.get("front_recessed_panel", False))
        back_recessed = bool(v.get("back_recessed_panel", False))
        # FIX254H: jak w programie głównym — pozwalamy słupkom realnie wejść
        # w materiał ściany; ograniczamy tylko wyjście poza zewnętrzny obrys.
        wall_embed = min(max(post_d * 0.08, 0.25), 0.7)
        left_touch_x = -v["case_w"] / 2.0 + v.get("wall_left", v["wall"]) + post_d / 2.0 - wall_embed
        right_touch_x = v["case_w"] / 2.0 - v.get("wall_right", v["wall"]) - post_d / 2.0 + wall_embed
        front_touch_y = -v["case_l"] / 2.0 + v.get("wall_front", v["wall"]) + post_d / 2.0 - wall_embed
        back_touch_y = v["case_l"] / 2.0 - v.get("wall_back", v["wall"]) - post_d / 2.0 + wall_embed

        outer_min_x = -v["case_w"] / 2.0 + post_d / 2.0
        outer_max_x = v["case_w"] / 2.0 - post_d / 2.0
        outer_min_y = -v["case_l"] / 2.0 + post_d / 2.0
        outer_max_y = v["case_l"] / 2.0 - post_d / 2.0

        if front_recessed or back_recessed:
            left_x = max(min(left_touch_x, outer_max_x), outer_min_x)
            right_x = max(min(right_touch_x, outer_max_x), outer_min_x)
        if front_recessed:
            front_y = max(min(front_touch_y, outer_max_y), outer_min_y)
        if back_recessed:
            back_y = max(min(back_touch_y, outer_max_y), outer_min_y)

        return max(float(v.get("under_h", 0.0) or 0.0), 2.5), {
            "fl": (left_x, front_y),
            "fr": (right_x, front_y),
            "bl": (left_x, back_y),
            "br": (right_x, back_y),
        }

    def refresh_auto_slide_posts(*_args):
        """Aktualizuje pola kreatora po zmianie wymiarów PCB, materiału lub trybu mocowania."""
        try:
            mount = vars_["pcb_mount"].get()
            v = computed_values()
            if mount == "Wsuwana płytka w słupki" and bool(vars_["slide_posts_auto"].get()):
                slide_post_h, slide_offset, _slot_h, _slot_depth, _slot_w, _post_xy = auto_slide_post_values(v)
                vars_["post_h"].set(f"{slide_post_h:.1f}")
                vars_["post_offset"].set(f"{slide_offset:.1f}")
            elif mount in ["Słupki z otworami", "Słupki z otworem + tylna podpora", "Słupki z otworem + tylne zatrzaski"] and bool(vars_["hole_posts_auto"].get()):
                hole_post_h, _post_xy = auto_pcb_hole_post_values(v)
                vars_["post_h"].set(f"{hole_post_h:.1f}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def update_from_template(event=None):
        # Zmiana kompletnego szablonu rozpoczyna nowy układ wejściowy, więc
        # stare ręczne korekty z Canvas nie mogą przechodzić między szablonami.
        if layout_manual_overrides:
            layout_manual_overrides.clear()
            _layout_preview_state["selected"] = None
            _layout_preview_state["selected_ids"] = set()
            _invalidate_layout_plan()
        name = vars_["template"].get()
        presets = {
            # FIX251T: domyślny start dopasowany do aktualnego zastosowania:
            # PCB 66 x 80 mm, DB9 z przodu i USB-C z tyłu.
            # Poprzednie 80 x 50 dawało wrażenie, że obudowa nie pasuje do płytki,
            # bo oś X/Y była odwrotna względem układu FRONT-BACK.
            "DB9 + USB-C PCB": ("Nowa obudowa", 66, 80, 14, True, False, False, False, False),
            "Uniwersalna PCB": ("Nowa obudowa", 80, 50, 14, False, False, False, False, False),
            "ESP32 / USB-C": ("ESP32 USB-C", 70, 38, 16, True, False, True, True, False),
            "TM5400": ("TM5400", 100, 60, 22, True, True, True, True, False),
            "OLED w pokrywce": ("OLED panel", 70, 45, 14, True, False, False, True, True),
            "18650 + ładowarka": ("Moduł 18650", 115, 42, 20, True, True, True, False, False),
            "Czujnik mini": ("Czujnik mini", 45, 32, 12, False, False, True, False, False),
        }
        title, bw, bl, bh, usb, power, led, button, oled = presets.get(name, presets["DB9 + USB-C PCB"])
        vars_["title"].set(title)
        vars_["board_w"].set(str(bw))
        vars_["board_l"].set(str(bl))
        vars_["board_th"].set("2" if name == "DB9 + USB-C PCB" else "1.6")
        vars_["board_h"].set(str(bh))
        vars_["usb_c"].set(usb)
        vars_["power"].set(power)
        vars_["led"].set(led)
        vars_["button"].set(button)
        vars_["oled"].set(oled)
        if name == "DB9 + USB-C PCB":
            vars_["side_margin"].set("2")
            vars_["bottom_margin"].set("2")
            vars_["wall"].set("2")
            vars_["front_panel_near_pcb"].set(True)
            vars_["back_panel_near_pcb"].set(True)
            vars_["front_panel_center_relief_w"].set("auto")
            vars_["back_panel_center_relief_w"].set("auto")
            vars_["thin_back_panel"].set(True)
            vars_["connector_offset_auto"].set(True)
            vars_["front_connector_overhang"].set("6.0")
            vars_["back_connector_overhang"].set("0.0")
            vars_["front_connector_target_gap"].set("1.2")
            vars_["back_connector_target_gap"].set("1.2")
        for key in [
            "micro_usb", "ethernet", "db9", "cable", "switch_rect", "vent_lid", "vent_side", "decor_lid", "decor_side",
            "theme_lid", "theme_front", "theme_back", "theme_left", "theme_right",
            "sensor_holes", "front_panel", "back_panel", "dividers", "mounting_holes", "io_labels",
        ]:
            vars_[key].set(False)
        vars_["pcb_holder"].set("Pudełko" not in vars_["project_type"].get() and "Organizer" not in vars_["project_type"].get())
        if name == "ESP32 / USB-C":
            vars_["front_panel"].set(True)
            vars_["io_labels"].set(True)
            vars_["pcb_mount"].set("Uchwyty krawędziowe")
        elif name == "TM5400":
            vars_["ethernet"].set(True)
            vars_["front_panel"].set(True)
            vars_["vent_side"].set(True)
            vars_["io_labels"].set(True)
            vars_["pcb_mount"].set("Słupki z otworami")
        elif name == "OLED w pokrywce":
            vars_["sensor_holes"].set(True)
            vars_["pcb_mount"].set("Słupki z otworami")
        elif name == "18650 + ładowarka":
            vars_["switch_rect"].set(True)
            vars_["back_panel"].set(True)
            vars_["io_labels"].set(True)
            vars_["pcb_mount"].set("Wsuwana płytka w słupki")
        elif name == "Czujnik mini":
            vars_["cable"].set(True)
            vars_["sensor_holes"].set(True)
            vars_["vent_lid"].set(True)
            vars_["pcb_mount"].set("Zatrzaski/klipsy krawędziowe")
        elif name == "DB9 + USB-C PCB":
            vars_["usb_c"].set(True)
            vars_["db9"].set(True)
            vars_["front_panel"].set(True)
            vars_["back_panel"].set(True)
            vars_["io_labels"].set(False)
            vars_["pcb_mount"].set("Wsuwana płytka w słupki")
        project_type = vars_["project_type"].get()
        if "Pudełko" in project_type:
            # Pudełko uniwersalne nie powinno automatycznie tworzyć płytki PCB ani słupków.
            vars_["pcb_mount"].set("Bez mocowania")
            vars_["pcb_holder"].set(False)
        if "Organizer" in project_type:
            # Organizer startuje jako pojemnik z przegrodami, bez elektroniki i bez słupków PCB.
            vars_["dividers"].set(True)
            vars_["pcb_mount"].set("Bez mocowania")
            vars_["pcb_holder"].set(False)
            vars_["front_panel"].set(False)
            vars_["back_panel"].set(False)
            vars_["io_labels"].set(False)
        if "Okrągła" in project_type:
            vars_["template"].set("Uniwersalna PCB")
        update_summary()

    def update_summary(*_args):
        try:
            update_panel_quick_summary()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        v = computed_values()
        warnings = []
        min_wall = min(v.get("wall_front", v["wall"]), v.get("wall_back", v["wall"]), v.get("wall_left", v["wall"]), v.get("wall_right", v["wall"]))
        if min_wall < 2.0:
            warnings.append("UWAGA: jedna ze ścianek ma poniżej 2.0 mm i może być delikatna.")
        if v.get("front_recessed_panel") or v.get("back_recessed_panel"):
            warnings.append(f"Panele wpuszczane od przodu: kreator pilnuje min. {v.get('panel_recess_safe_wall', 1.2):.1f} mm materiału za wpustem FRONT/BACK.")
        if v["side"] < 5:
            warnings.append("UWAGA: mały margines boczny utrudni słupki i otwory.")
        if v["case_h"] < 18:
            warnings.append("UWAGA: bardzo niska obudowa, sprawdź złącza i przewody.")
        for note in v.get("design_notes", ()):
            warnings.append(f"AUTO 2.0: {note}.")
        try:
            layout_plan = current_layout_plan(v)
            layout_hard = list(layout_plan.get("hard_issues", ()))
            layout_mode = "AUTO" if bool(vars_["wizard2_auto_layout"].get()) else "RĘCZNIE"
            layout_status = (
                f"Planer 2.0: {layout_mode} | OK | przesunięto {layout_plan.get('moved_count', 0)} "
                f"| odstęp {layout_plan.get('collision_margin', 0.0):.1f} mm | krawędź {layout_plan.get('edge_margin', 0.0):.1f} mm"
                if not layout_hard else
                f"Planer 2.0: {layout_mode} | PROBLEMY {len(layout_hard)} | odstęp {layout_plan.get('collision_margin', 0.0):.1f} mm | krawędź {layout_plan.get('edge_margin', 0.0):.1f} mm"
            )
            for issue in layout_hard[:5]:
                warnings.append(f"PLANER 2.0: {issue.message}")
            if len(layout_hard) > 5:
                warnings.append(f"PLANER 2.0: +{len(layout_hard) - 5} dalszych problemów.")
        except Exception as layout_error:
            layout_plan = {"placements": (), "moved_count": 0, "hard_issues": ()}
            layout_status = f"Planer 2.0: błąd analizy — {layout_error}"
            warnings.append(layout_status)
        lines = [
            f"Projekt: {vars_['title'].get()}",
            f"Typ: {vars_['project_type'].get()}",
            f"Konstrukcja: {'2 połówki poziome' if vars_['closure'].get() == RIDGE_CLOSURE_NAME else vars_['construction_mode_wizard'].get()}",
            f"Materiał / profil FDM: {vars_['material'].get()} / {v['technology_profile']}",
            f"Biblioteka 2.0: złącza / wentylacje / ozdobniki = presety CaseLab; motyw = styl całej obudowy | OLED/TFT: {vars_['display_preset_wizard'].get()}",
            layout_status,
            f"Luzy 2.0: ogólny {v['clearance']:.2f} | panel {v['panel_clearance']:.2f} | ramka TFT {v['bezel_fit_clearance_side']:.2f}/str. | light-pipe {v['lightpipe_clearance_side']:.2f}/str.",
            (f"Podział 2.0: Z={v['split_z']:.1f} mm — {v['split_mode']} ({v['split_reason']})" if ('2 połówki' in vars_['construction_mode_wizard'].get() or vars_['closure'].get() == RIDGE_CLOSURE_NAME) else "Podział 2.0: nie dotyczy"),
            ("Strefy chronione Z: " + ", ".join(f"{name} {lo:.1f}–{hi:.1f}" for name, lo, hi in v["split_zones"]) if v["split_zones"] else "Strefy chronione Z: brak"),
            f"Zewnętrzne: X={v['case_w']:.1f}  Y={v['case_l']:.1f}  Z={v['case_h']:.1f} mm",
            f"PCB: {v['board_w']:.1f} x {v['board_l']:.1f} x {v['board_th']:.1f} mm | podstawa/bottom {v['bottom']:.1f} mm",
            f"Wewnętrzne ok.: X={v['board_w'] + 2*v['side']:.1f}  Y={v['board_l'] + 2*v['side']:.1f} mm",
            (f"Ścianki: FRONT={v['wall_front']:.1f} BACK={v['wall_back']:.1f} LEFT={v['wall_left']:.1f} RIGHT={v['wall_right']:.1f} mm | luz druku: {v['clearance']:.2f} mm" if (bool(vars_.get('wall_individual', tk.BooleanVar(value=False)).get()) or v.get("front_recessed_panel") or v.get("back_recessed_panel")) else f"Ścianki: wspólna {v['wall_common']:.1f} mm | luz druku: {v['clearance']:.2f} mm"),
            f"Pokrywka: {vars_['closure'].get()}",
            (
                "RIDGE: próg 8.0 mm | wysunięcie 0.50 | gniazdo 0.55 | korekta 0.10 | joint 0.18"
                if vars_["closure"].get() == RIDGE_CLOSURE_NAME
                else (f"Rant pokrywki: 2.0 mm | wsunięcie: {parse_mm('lid_rim_inset_wizard', 1.0):.1f} mm" if vars_["closure"].get() == "Pokrywka rant" else f"Rant pokrywki: {1.8 if vars_['closure'].get() == 'Nasadzana na górną krawędź' else 1.6:.1f} mm | wsunięcie: {parse_mm('lid_rim_inset_wizard', 1.0):.1f} mm")
            ),
            f"PCB: {vars_['pcb_mount'].get()} | słupki {parse_mm('post_h', 10):.1f} x Ø{parse_mm('post_d', 7):.1f} mm | offset {parse_mm('post_offset', 8):.1f} mm",
            ((f"Wsuwanie PCB: FRONT → BACK; szczeliny BACK otwarte do FRONT; pod PCB efektywnie {v.get('under_h', parse_mm('pcb_under_h', 4)):.1f} mm; PCB Y offset={v.get('pcb_y_offset', 0):.1f} mm; głębokość szczeliny auto od średnicy słupka; auto={'ON' if vars_['slide_posts_auto'].get() else 'OFF'}") if vars_["pcb_mount"].get() == "Wsuwana płytka w słupki" else (f"Słupki z otworem: auto pod PCB={'ON' if vars_['hole_posts_auto'].get() else 'OFF'}, margines od krawędzi PCB={parse_mm('pcb_post_edge_margin', 5):.1f} mm" if vars_["pcb_mount"].get() in ["Słupki z otworami", "Słupki z otworem + tylna podpora", "Słupki z otworem + tylne zatrzaski"] else "Wsuwanie PCB: nie dotyczy")),
            (f"Złącza: FRONT wystaje {v.get('front_overhang', 0):.1f} mm / luz {v.get('front_target_gap', 0):.1f} mm, BACK wystaje {v.get('back_overhang', 0):.1f} mm / luz {v.get('back_target_gap', 0):.1f} mm; cienki panel BACK={'ON' if vars_['thin_back_panel'].get() else 'OFF'} {parse_mm('thin_back_panel_th', 1.2):.1f} mm"),
            f"Panele: front {vars_['front_panel_mount'].get()} | back {vars_['back_panel_mount'].get()}",
            (
                f"LiPo: {parse_mm('battery_lipo_w_wizard', 35):.1f} x {parse_mm('battery_lipo_l_wizard', 50):.1f} x {parse_mm('battery_lipo_h_wizard', 6):.1f} mm | "
                f"{'wnęka od spodu' if bool(vars_['battery_lipo_pocket_enabled_wizard'].get()) else 'ramka na dnie'} | "
                f"klapka={'ON' if bool(vars_['battery_lipo_hatch_enabled_wizard'].get()) else 'OFF'} | "
                f"przewody={'ON' if (bool(vars_['battery_lipo_pocket_wire_holes_wizard'].get()) or bool(vars_['battery_lipo_wire_channel_wizard'].get())) else 'OFF'}"
                if bool(vars_["battery_lipo_enabled_wizard"].get()) else "LiPo: OFF"
            ),
            "",
            "Doda elementy:",
        ]
        feature_summary = [
            ("usb_c", "USB-C", lambda: wall_pos_text("usb_c_wall", "usb_c_x", "usb_c_z")),
            ("micro_usb", "Micro USB", lambda: wall_pos_text("micro_usb_wall", "micro_usb_x", "micro_usb_z")),
            ("power", "zasilanie DC", lambda: wall_pos_text("power_wall", "power_x", "power_z")),
            ("ethernet", "RJ45", lambda: wall_pos_text("ethernet_wall", "ethernet_x", "ethernet_z")),
            ("db9", "DB9 / D-sub", lambda: wall_pos_text("db9_wall", "db9_x", "db9_z")),
            ("cable", "przepust przewodu", lambda: wall_pos_text("cable_wall", "cable_x", "cable_z")),
            ("led", "LED", lambda: wall_pos_text("led_wall", "led_x", "led_y")),
            ("lightpipe", "light-pipe (biblioteka)", lambda: wall_pos_text("lightpipe_wall", "lightpipe_x", "lightpipe_y")),
            ("button", "przycisk", lambda: wall_pos_text("button_wall", "button_x", "button_y")),
            ("switch_rect", "przełącznik", lambda: wall_pos_text("switch_wall", "switch_x", "switch_z")),
            ("oled", "okno OLED/TFT", lambda: wall_pos_text("oled_wall", "oled_x", "oled_y")),
            ("vent_lid", lambda: f"wentylacja LID: {vars_['vent_lid_preset_wizard'].get()}", lambda: wall_pos_text("vent_lid_wall", "vent_lid_x", "vent_lid_y")),
            ("vent_side", lambda: f"wentylacja: {vars_['vent_side_preset_wizard'].get()}", lambda: wall_pos_text("vent_side_wall", "vent_side_x", "vent_side_z")),
            ("decor_lid", lambda: f"ozdobnik LID: {vars_['decor_lid_preset_wizard'].get()}", lambda: wall_pos_text("decor_lid_wall", "decor_lid_x", "decor_lid_y")),
            ("decor_side", lambda: f"ozdobnik: {vars_['decor_side_preset_wizard'].get()}", lambda: wall_pos_text("decor_side_wall", "decor_side_x", "decor_side_z")),
            ("sensor_holes", "otwory czujnika", lambda: "automatycznie, LID"),
            ("front_panel", "panel front", lambda: f"FRONT X={vars_['front_panel_x_wizard'].get()} Z={vars_['front_panel_z_wizard'].get()} W={vars_['front_panel_w_wizard'].get()} H={vars_['front_panel_h_wizard'].get()} | dół/góra={_fmt_panel_mm(_wizard_panel_metrics('front')[2])}/{_fmt_panel_mm(_wizard_panel_metrics('front')[3])} mm"),
            ("back_panel", "panel tylny", lambda: f"BACK X={vars_['back_panel_x_wizard'].get()} Z={vars_['back_panel_z_wizard'].get()} W={vars_['back_panel_w_wizard'].get()} H={vars_['back_panel_h_wizard'].get()} | dół/góra={_fmt_panel_mm(_wizard_panel_metrics('back')[2])}/{_fmt_panel_mm(_wizard_panel_metrics('back')[3])} mm"),
            ("dividers", "przegrody", lambda: "automatycznie"),
            ("mounting_holes", "otwory montażowe dna", lambda: "narożniki dna"),
            ("text_label", "napis", lambda: wall_pos_text("text_label_wall", "text_label_x", "text_label_y")),
            ("io_labels", "opisy I/O", lambda: "przy zaznaczonych złączach"),
        ]
        any_feature = False
        for key, label, pos_fn in feature_summary:
            if vars_[key].get():
                any_feature = True
                qty = start_count(key) if f"{key}_count" in vars_ else 1
                qty_txt = f" ×{qty}" if qty > 1 else ""
                label_text = label() if callable(label) else label
                lines.append(f"- {label_text}{qty_txt} ({pos_fn()})")
        _universal_selection = current_universal_theme_selection()
        if _universal_selection["enabled"]:
            any_feature = True
            lines.append(f"- {current_universal_theme_summary()}")
        # A50C: typ LID jest niezależny od motywu całej obudowy. Można więc
        # wybrać klasyczną obudowę bez A47 i nadal wygenerować LID z ruchomym TFT.
        if bool(vars_["tilting_display_enabled_wizard"].get()):
            any_feature = True
            lines.append(
                f"- LID z ruchomym TFT A50H9: {vars_['tilting_display_mode_wizard'].get()}, "
                f"konstrukcja {vars_['tilting_display_lid_integration_mode_wizard'].get()}, "
                f"kąt {vars_['tilting_display_angle_wizard'].get()}°, mocowanie {vars_['tilting_display_mount_mode_wizard'].get()}, "
                f"okno z wybranego TFT projektu"
            )
        _theme_enabled = [key for key in ("theme_lid", "theme_front", "theme_back", "theme_left", "theme_right") if bool(vars_[key].get())]
        if _theme_enabled:
            any_feature = True
            _theme_name = str(vars_["theme_kit_name_wizard"].get() or DEFAULT_CASE_THEME_KIT)
            _theme_surfaces = ", ".join(key.replace("theme_", "").upper() for key in _theme_enabled)
            lines.append(f"- zestaw ozdobników {_theme_name}: {_theme_surfaces}")
        if not any_feature:
            lines.append("- brak — elementy startowe są domyślnie wyłączone")
        if layout_manual_overrides:
            lines += ["", f"Korekty ręczne z podglądu 2D: {len(layout_manual_overrides)}"]
            placement_map = layout_plan.get("placement_map", {})
            for item_id in sorted(layout_manual_overrides)[:12]:
                p = placement_map.get(item_id)
                if p is not None:
                    axis_u = "Y" if p.surface in ("left", "left_inside", "right", "right_inside") else "X"
                    axis_v = "Y" if p.surface in ("lid", "lid_inside", "bottom", "bottom_inside") else "Z"
                    lines.append(f"- {p.label}: {p.surface.upper()} {axis_u}={p.preferred_u:.1f} {axis_v}={p.preferred_v:.1f}")
            if len(layout_manual_overrides) > 12:
                lines.append(f"- ... +{len(layout_manual_overrides) - 12} kolejnych korekt")
        moved = [p for p in layout_plan.get("placements", ()) if getattr(p, "moved", False) and getattr(p, "valid", False)]
        if moved:
            lines += ["", "AUTO rozmieszczenie 2.0:"]
            for p in moved[:12]:
                lines.append(f"- {p.label}: {_layout_placement_text(p)}")
            if len(moved) > 12:
                lines.append(f"- ... +{len(moved) - 12} kolejnych przesunięć")
        if warnings:
            lines += ["", "Kontrola:"] + [f"- {w}" for w in warnings]
        summary_text.configure(state="normal")
        summary_text.delete("1.0", "end")
        summary_text.insert("end", "\n".join(lines))
        summary_text.configure(state="disabled")
        _draw_layout_preview(layout_plan)

    layout_preview_surface_cb.bind("<<ComboboxSelected>>", lambda event=None: _clear_layout_preview_selection())
    layout_preview_canvas.bind("<Configure>", lambda event=None: _draw_layout_preview())
    layout_preview_canvas.bind("<ButtonPress-1>", _on_layout_preview_press)
    layout_preview_canvas.bind("<B1-Motion>", _on_layout_preview_motion)
    layout_preview_canvas.bind("<ButtonRelease-1>", _on_layout_preview_release)
    for _key_name in ("Left", "Right", "Up", "Down"):
        layout_preview_canvas.bind(f"<KeyPress-{_key_name}>", _on_layout_preview_key)

    # Gdy użytkownik po przeciąganiu wpisze nową bazową X/Y/Z lub zmieni
    # powierzchnię w formularzu, ręczny override danego typu jest kasowany.
    # W przeciwnym razie niewidoczna korekta Canvas wygrywałaby z nowym polem.
    _layout_override_sources = {
        "usb_c": ("usb_c_wall", "usb_c_x", "usb_c_z"),
        "micro_usb": ("micro_usb_wall", "micro_usb_x", "micro_usb_z"),
        "power": ("power_wall", "power_x", "power_z"),
        "ethernet": ("ethernet_wall", "ethernet_x", "ethernet_z"),
        "db9": ("db9_wall", "db9_x", "db9_z"),
        "cable": ("cable_wall", "cable_x", "cable_z"),
        "led": ("led_wall", "led_x", "led_y"),
        "lightpipe": ("lightpipe_wall", "lightpipe_x", "lightpipe_y"),
        "button": ("button_wall", "button_x", "button_y"),
        "switch_rect": ("switch_wall", "switch_x", "switch_z"),
        "oled": ("oled_wall", "oled_x", "oled_y", "display_preset_wizard"),
        "vent_lid": ("vent_lid_x", "vent_lid_y", "vent_lid_preset_wizard"),
        "vent_side": ("vent_side_wall", "vent_side_x", "vent_side_z", "vent_side_preset_wizard"),
        "decor_lid": ("decor_lid_x", "decor_lid_y", "decor_lid_preset_wizard"),
        "decor_side": ("decor_side_wall", "decor_side_x", "decor_side_z", "decor_side_preset_wizard"),
        "theme_lid": ("theme_lid_x", "theme_lid_y", "theme_kit_name_wizard"),
        "theme_front": ("theme_front_x", "theme_front_z", "theme_kit_name_wizard"),
        "theme_back": ("theme_back_x", "theme_back_z", "theme_kit_name_wizard"),
        "theme_left": ("theme_left_x", "theme_left_z", "theme_kit_name_wizard"),
        "theme_right": ("theme_right_x", "theme_right_z", "theme_kit_name_wizard"),
    }
    for _feature_key, _source_keys in _layout_override_sources.items():
        for _source_key in _source_keys:
            try:
                vars_[_source_key].trace_add(
                    "write", lambda *_a, fk=_feature_key: _clear_layout_overrides_for_feature(fk)
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # Selektory PRESET/MOTYW/STYL wymagają update_summary(), więc inicjalizujemy
    # je dopiero tutaj, gdy callback jest już zdefiniowany.
    _refresh_simple_motif(reset_surfaces=False)

    for var in vars_.values():
        try:
            var.trace_add("write", update_summary)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    for key in ["pcb_mount", "slide_posts_auto", "hole_posts_auto", "pcb_post_edge_margin", "board_w", "board_l", "board_th", "pcb_under_h", "side_margin", "wall", "wall_individual", "wall_front_wizard", "wall_back_wizard", "wall_left_wizard", "wall_right_wizard", "post_d", "material", "panel_clearance_wizard", "panel_press_tab_count_wizard", "panel_press_tab_w_wizard", "panel_press_tab_h_wizard", "panel_press_tab_depth_wizard", "panel_press_tab_clearance_wizard", "battery_lipo_enabled_wizard", "battery_lipo_w_wizard", "battery_lipo_l_wizard", "battery_lipo_h_wizard", "battery_lipo_clearance_wizard", "battery_lipo_x_wizard", "battery_lipo_y_wizard", "battery_lipo_auto_raise_pcb_wizard", "battery_lipo_tray_enabled_wizard", "battery_lipo_tray_wall_wizard", "battery_lipo_tray_h_wizard", "battery_lipo_tray_gap_wizard", "battery_lipo_tray_end_stops_wizard", "battery_lipo_wire_channel_wizard", "battery_lipo_wire_channel_side_wizard", "battery_lipo_wire_channel_w_wizard", "battery_lipo_pocket_enabled_wizard", "battery_lipo_pocket_wall_wizard", "battery_lipo_pocket_h_wizard", "battery_lipo_pocket_gap_wizard", "battery_lipo_pocket_wire_holes_wizard", "battery_lipo_pocket_wire_hole_side_wizard", "battery_lipo_pocket_wire_hole_d_wizard", "battery_lipo_pocket_wire_hole_spacing_wizard", "battery_lipo_hatch_enabled_wizard", "battery_lipo_hatch_screw_enabled_wizard", "front_panel_near_pcb", "back_panel_near_pcb", "front_panel_center_relief_w", "back_panel_center_relief_w", "pcb_y_offset", "connector_offset_auto", "front_connector_overhang", "back_connector_overhang", "front_connector_target_gap", "back_connector_target_gap",
                "usb_c_count", "micro_usb_count", "power_count", "ethernet_count", "db9_count", "cable_count", "led_count", "lightpipe_count", "button_count", "switch_rect_count", "oled_count", "vent_lid_count", "vent_side_count", "decor_lid_count", "decor_side_count", "sensor_holes_count", "mounting_holes_count", "text_label_count"]:
        try:
            vars_[key].trace_add("write", refresh_auto_slide_posts)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    refresh_auto_slide_posts()
    update_summary()

    def make_hole(name, wall, kind, x, y, z, w, h, radius=0.0):
        return {
            "name": name,
            "wall": wall,
            "type": kind,
            "feature_mode": "cut",
            "x": x,
            "y": y,
            "z": z,
            "w": w,
            "h": h,
            "radius": radius,
            "enabled": True,
            "locked": False,
        }

    def apply_wizard():
        transaction_guard = None
        transaction_committed = False
        try:
            v = validate_wizard_values()
            if v is None:
                return

            edit_original_path = getattr(app, "current_project_path", None) if edit_mode else None
            # A32: w dokładnym trybie edycji zachowujemy otwory/napisy dodane
            # później ręcznie w głównym CaseLabie. Starszy projekt A30/A31 nie
            # posiadał znaczników własności i jest świadomie migrowany pełnym
            # przeliczeniem po potwierdzeniu użytkownika.
            preserved_manual_holes = []
            preserved_manual_texts = []
            if edit_mode and not legacy_edit_mode:
                manifest_ids = set()
                _m = getattr(app, "_wizard2_bridge_manifest", None)
                if isinstance(_m, dict):
                    for _inst in _m.get("instances", []):
                        if isinstance(_inst, dict):
                            manifest_ids.add(str(_inst.get("instance_id", "") or ""))
                for _row in list(getattr(app, "holes", []) or []):
                    _instance_id = str(_row.get("preset_instance_id", "") or "")
                    if not bool(_row.get(WIZARD2_OWNED_FIELD, False)) and _instance_id not in manifest_ids:
                        preserved_manual_holes.append(deepcopy(dict(_row)))
                for _row in list(getattr(app, "text_items", []) or []):
                    if not bool(_row.get(WIZARD2_OWNED_FIELD, False)):
                        preserved_manual_texts.append(deepcopy(dict(_row)))

            project_title = vars_["title"].get().strip() or "Nowa obudowa"
            project_file_name = safe_filename(project_title) + ".caselab.json"
            closure = vars_["closure"].get()
            effective_construction = (
                "2 połówki poziome" if closure == RIDGE_CLOSURE_NAME
                else vars_["construction_mode_wizard"].get()
            )
            split_line = (
                f"Podział 2.0: Z={v['split_z']:.1f} mm ({v['split_mode']}: {v['split_reason']})\n"
                if effective_construction == "2 połówki poziome" else ""
            )
            validated_layout_plan = current_layout_plan(v, force=True)
            layout_line = (
                f"Planer 2.0: {'AUTO' if validated_layout_plan.get('auto_place') else 'RĘCZNIE'} — OK; "
                f"przesunięto {validated_layout_plan.get('moved_count', 0)} elementów; "
                f"odstęp {validated_layout_plan.get('collision_margin', 0.0):.1f} mm\n"
            )
            confirm_text = (
                ("Czy ustawienia kreatora są OK i zastosować zmiany do istniejącego projektu?\n\n"
                 if edit_mode else "Czy ustawienia kreatora są OK i utworzyć projekt?\n\n")
                + f"Nazwa projektu: {project_title}\n"
                f"Plik projektu: {project_file_name}\n"
                f"Typ: {vars_['project_type'].get()}\n"
                f"Konstrukcja: {effective_construction}\n"
                f"{split_line}"
                f"{layout_line}"
                f"Obudowa: X={v['case_w']:.1f}  Y={v['case_l']:.1f}  Z={v['case_h']:.1f} mm\n"
                f"Pokrywka/zamykanie: {vars_['closure'].get()}\n"
                f"Mocowanie PCB: {vars_['pcb_mount'].get()}\n"
                f"LiPo pod PCB: {'ON' if bool(vars_['battery_lipo_enabled_wizard'].get()) else 'OFF'}\n"
                f"Panele wciskane: {'ON' if (parse_mm('panel_press_tab_count_wizard', 4) > 0) else 'OFF'}\n"
                f"{current_universal_theme_summary()}\n\n"
                + (
                    "TRYB MIGRACJI A30/A31: projekt nie ma pełnej migawki formularza A32. "
                    "Zostanie zregenerowany z odtworzonych ustawień; wykonana zostanie kopia zapasowa."
                    if legacy_edit_mode else
                    (f"Aktualizacja zachowa ręcznie dodane Otwory/Napisy: {len(preserved_manual_holes)} / {len(preserved_manual_texts)}. "
                     "Parametry obudowy kontrolowane przez Kreator 2.0 zostaną przeliczone." if edit_mode else
                     "Niezapisane zmiany w aktualnym projekcie zostaną zastąpione.")
                )
            )
            if not messagebox.askyesno("Kreator 2.0 — potwierdzenie", confirm_text, parent=win):
                return

            # FIX251H: przed zastąpieniem bieżącego projektu kreatorem
            # zapisujemy aktualny stan do kopii zapasowej.
            transaction_guard = begin_wizard_transaction(
                app, "before_wizard2_edit" if edit_mode else "before_wizard"
            )

            if edit_mode:
                _target_desc = str(edit_original_path) if edit_original_path else project_file_name
                save_after_create = messagebox.askyesno(
                    "Kreator 2.0 — aktualizacja",
                    "Czy po zastosowaniu zmian zapisać zaktualizowany projekt?\n\n"
                    f"{_target_desc}",
                    parent=win,
                )
            else:
                save_after_create = messagebox.askyesno(
                    "Kreator 2.0 — zapis",
                    "Czy zapisać projekt od razu pod nazwą:\n\n"
                    f"{project_file_name}\n\n"
                    "Zapis będzie wykonany w katalogu projekty.",
                    parent=win,
                )

            project_type = vars_["project_type"].get()
            if "Pudełko" in project_type or "Organizer" in project_type:
                # W tych trybach kreator nie powinien wymuszać elektroniki/PCB.
                vars_["pcb_mount"].set("Bez mocowania")
            if "Organizer" in project_type:
                vars_["dividers"].set(True)

            # FIX250I: jeżeli element startowy wskazuje panel_front/panel_back,
            # włącz odpowiedni panel automatycznie. Użytkownik nie musi dodatkowo
            # zaznaczać „Panel front/back jako osobny moduł”.
            need_panel_front, need_panel_back = wizard_panel_targets()
            if need_panel_front:
                vars_["front_panel"].set(True)
            if need_panel_back:
                vars_["back_panel"].set(True)

            # Zamrażamy dokładnie plan zaakceptowany w oknie potwierdzenia.
            # Dalsze ustawianie parametrów aplikacji nie może go przeliczyć.
            layout_plan_cache["apply_plan"] = validated_layout_plan

            app._set_defaults()
            # R4.3: jawny draft Wizard2; bazowy zestaw otworów publikujemy
            # pojedynczą komendą przed uruchomieniem theme-kitów.
            wizard_holes = []

            # A29: oczekiwania mostu są budowane z zaakceptowanego planu i
            # aktywnej definicji biblioteki. Po utworzeniu projektu porównamy
            # je z rekordami, które faktycznie znalazły się w modelu CaseLab.
            bridge_expectations = []
            display_bridge_expectation = None

            def append_library_preset(feature_key, index, preset_name, *, wall, x, y, z,
                                      instance_suffix="", lightpipe_clearance_side=None):
                rows = instantiate_library_preset(
                    preset_name, wall=wall, x=x, y=y, z=z,
                    instance_suffix=instance_suffix,
                    lightpipe_clearance_side=lightpipe_clearance_side,
                    service=wizard2_preset_service,
                )
                wizard_holes.extend(rows)
                u, vv = project_to_local(wall, x, y, z)
                bridge_expectations.append(make_preset_expectation(
                    feature_key=feature_key, index=index, preset_name=preset_name,
                    holes=rows, surface=wall, u=u, v=vv,
                    lightpipe_clearance_side=lightpipe_clearance_side,
                ))
                return rows

            app.editing_hole_index = None
            app._active_hole_identity = None
            app.editing_text_index = None
            app.set_current_project_path(edit_original_path if edit_mode else None)
            app._last_saved_project_hash = None
            app.set_project_title(vars_["title"].get().strip() or "Nowa obudowa")

            round_case = "Okrągła" in vars_["project_type"].get()
            if hasattr(app, "case_shape"):
                app.case_shape.set("okrągła" if round_case else "prostokątna")
            closure = vars_["closure"].get()
            effective_construction = (
                "2 połówki poziome" if closure == RIDGE_CLOSURE_NAME
                else vars_["construction_mode_wizard"].get()
            )
            if hasattr(app, "shell_construction_mode"):
                app.shell_construction_mode.set(effective_construction)
                app.on_shell_construction_mode_changed()
            # Kreator 2.0 nie wymusza już 50/50. Silnik wybiera najbliższy
            # środkowi bezpieczny szew poza chronioną strefą PCB/elementów.
            if app.is_two_halves_mode(effective_construction):
                app.set_entry_value("shell_split_z", v["split_z"])
                app.set_entry_value("shell_upper_h", v["split_upper_h"])
                app.set_entry_value("shell_upper_top_th", 2.4 if vars_["material"].get() != "PLA" else 2.2)
                app.set_entry_value("shell_preview_gap", 6.0)
            if hasattr(app, "corner_style"):
                app.corner_style.set("round")

            app.set_entry_value("case_w", v["case_w"])
            app.set_entry_value("case_l", v["case_l"])
            app.set_entry_value("case_h", v["case_h"])
            app.set_entry_value("wall_front", v["wall_front"])
            app.set_entry_value("wall_back", v["wall_back"])
            app.set_entry_value("wall_left", v["wall_left"])
            app.set_entry_value("wall_right", v["wall_right"])
            app.set_entry_value("round_wall", v["wall"])
            app.set_entry_value("bottom", max(v["bottom"], 2.0))
            app.set_entry_value("lid_th", 2.4 if vars_["material"].get() != "PLA" else 2.2)
            app.set_entry_value("corner_r", parse_mm("corner_r", 5))
            app.set_entry_value("clearance", v["clearance"])
            # W1746B3Z1A20: wyspecjalizowane luzy wynikają z profilu FDM.
            # Nie wszystkie mają globalny parametr projektu; ustawiamy tylko te,
            # które istnieją w aktualnym modelu CaseLab.
            try:
                app.set_entry_value("panel_clearance", v["panel_clearance"])
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                app.set_entry_value("lid_display_bezel_fit_clearance", v["bezel_fit_clearance_side"])
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            app.set_entry_value("round_d", max(v["case_w"], v["case_l"]))
            app.set_entry_value("round_post_circle_d", max(min(v["case_w"], v["case_l"]) - 20, 20))
            app.set_entry_value("round_post_count", 4)

            closure = vars_["closure"].get()
            lid_style_value = "outer_skirt" if closure == "Nasadzana na górną krawędź" else "inner_rim"
            if closure == "Bez śrub":
                lid_style_value = "flat"
            if hasattr(app, "lid_style"):
                app.lid_style.set(lid_style_value)
            if hasattr(app, "round_lid_style"):
                app.round_lid_style.set(lid_style_value if lid_style_value != "flat" else "inner_rim")
            app.set_entry_value("lid_gap", 0.22 if closure == "Na wcisk od góry" else v["clearance"])
            app.set_entry_value("lid_rim_h", 5.0 if closure in ["Na wcisk od góry", "Nasadzana na górną krawędź", "Pokrywka rant"] else 4.0)
            app.set_entry_value("lid_rim_wall", 2.0 if closure == "Pokrywka rant" else (1.8 if closure == "Nasadzana na górną krawędź" else 1.6))
            # FIX250D: kreator nie może wpisywać 0, bo główna walidacja wymaga dodatniego wsunięcia rantu.
            app.set_entry_value("lid_rim_inset", max(parse_mm("lid_rim_inset_wizard", 1.0), 0.1))
            # FIX250O: opcjonalny cienki panel tylny blisko PCB.
            # Uwaga: w obecnym modelu panel_th jest parametrem wspólnym dla panelu FRONT/BACK,
            # dlatego zmieniamy go tylko na żądanie z kreatora.
            if bool(vars_["thin_back_panel"].get()):
                app.set_entry_value("panel_th", max(parse_mm("thin_back_panel_th", 1.2), 0.6))

            screw_hole = 2.8 if "M3" in closure else 2.3
            screw_head = 6.0 if "M3" in closure else 5.0
            posts_on = closure in {"Śruby M3", "Śruby M2.5"}
            if hasattr(app, "body_posts_var"):
                app.body_posts_var.set(1 if posts_on else 0)
            if hasattr(app, "lid_mount_holes_var"):
                app.lid_mount_holes_var.set(1 if posts_on else 0)
            if hasattr(app, "lid_snaps_var"):
                app.lid_snaps_var.set(1 if closure == "Zatrzaski" else 0)
            if hasattr(app, "body_snap_receivers_var"):
                app.body_snap_receivers_var.set(1 if closure == "Zatrzaski" else 0)

            # W1746B3Z1A19 — Kreator 2.0 potrafi utworzyć aktualny system RIDGE
            # bez uruchamiania starych kulek/cantileverów. Wszystkie parametry
            # pochodzą z jednego profilu silnika, żeby kreator i główny projekt
            # nie rozjeżdżały się przy kolejnych poprawkach.
            if closure == RIDGE_CLOSURE_NAME:
                for key, value in ridge_closure_profile().items():
                    try:
                        app.set_entry_value(key, value)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            else:
                for key, value in {
                    "shell_snap_ridge_enabled": 0,
                    "shell_cantilever_enabled": 0,
                }.items():
                    try:
                        app.set_entry_value(key, value)
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            app.set_entry_value("lid_snap_w", 10)
            app.set_entry_value("lid_snap_d", 3)
            app.set_entry_value("lid_snap_h", 3)
            app.set_entry_value("body_snap_clearance", v["clearance"])
            app.set_entry_value("screw_hole_d", screw_hole)
            app.set_entry_value("screw_head_d", screw_head)
            pcb_mount = vars_["pcb_mount"].get()
            effective_post_h = max(parse_mm("post_h", 10), float(v.get("under_h", 0.0) or 0.0))
            effective_post_offset = parse_mm("post_offset", 8)
            effective_slot_h = max(v["board_th"] + v["clearance"], 1.8)
            effective_slot_depth = max(parse_mm("post_d", 7) * 0.65, 4.5)
            effective_slot_w = min(max(v["board_w"] * 0.18, 8), 16)
            effective_post_xy = None
            if pcb_mount == "Wsuwana płytka w słupki" and bool(vars_["slide_posts_auto"].get()):
                effective_post_h, effective_post_offset, effective_slot_h, effective_slot_depth, effective_slot_w, effective_post_xy = auto_slide_post_values(v)
                vars_["post_h"].set(f"{effective_post_h:.1f}")
                vars_["post_offset"].set(f"{effective_post_offset:.1f}")
            elif pcb_mount in ["Słupki z otworami", "Słupki z otworem + tylna podpora", "Słupki z otworem + tylne zatrzaski"] and bool(vars_["hole_posts_auto"].get()):
                effective_post_h, effective_post_xy = auto_pcb_hole_post_values(v)
                vars_["post_h"].set(f"{effective_post_h:.1f}")

            app.set_entry_value("post_d", parse_mm("post_d", 7))
            app.set_entry_value("body_post_d", parse_mm("post_d", 7))
            app.set_entry_value("body_post_h", effective_post_h)
            app.set_entry_value("body_post_hole_d", screw_hole)
            app.set_entry_value("post_h", effective_post_h)
            app.set_entry_value("post_offset", effective_post_offset)

            pcb_uses_posts = pcb_mount in ["Słupki z otworami", "Słupki z otworem + tylna podpora", "Słupki z otworem + tylne zatrzaski", "Wsuwana płytka w słupki"]
            pcb_uses_edge = pcb_mount in ["Uchwyty krawędziowe", "Zatrzaski/klipsy krawędziowe"]
            if hasattr(app, "body_posts_var"):
                app.body_posts_var.set(1 if (posts_on or pcb_uses_posts) else 0)
            # FIX250B: dla „Wsuwana płytka w słupki” domyślny kierunek wsuwania to FRONT -> BACK.
            # W obecnej geometrii szczelina słupka jest wycięta w stronę -Y, czyli w stronę FRONT.
            # Dlatego szczeliny włączamy tylko w słupkach BACK (BL/BR), aby płytka wsuwana od frontu
            # weszła w tylne słupki. Przednie słupki zostają normalne i nie tworzą mylących nacięć.
            if pcb_mount == "Wsuwana płytka w słupki":
                if hasattr(app, "body_post_mode"):
                    app.body_post_mode.set("pełne bez otworu")
                post_modes = {
                    "post_fl_mode": "pełne bez otworu",
                    "post_fr_mode": "pełne bez otworu",
                    "post_bl_mode": "ze szczeliną PCB",
                    "post_br_mode": "ze szczeliną PCB",
                }
            elif pcb_mount in ["Słupki z otworem + tylna podpora", "Słupki z otworem + tylne wycięcie PCB", "Słupki z otworem + tylne zatrzaski"]:
                if hasattr(app, "body_post_mode"):
                    app.body_post_mode.set("normalne z otworem")
                post_modes = {
                    "post_fl_mode": "normalne z otworem",
                    "post_fr_mode": "normalne z otworem",
                    "post_bl_mode": "z otworem + tylna podpora",
                    "post_br_mode": "z otworem + tylna podpora",
                }
            else:
                post_modes = {name: "normalne z otworem" for name in ["post_fl_mode", "post_fr_mode", "post_bl_mode", "post_br_mode"]}
                if hasattr(app, "body_post_mode"):
                    app.body_post_mode.set("normalne z otworem")
            for post_name, mode_value in post_modes.items():
                if hasattr(app, post_name):
                    getattr(app, post_name).set(mode_value)

            # FIX253Y: przy mocowaniu na słupkach z otworem również pozycjonujemy
            # słupki względem obrysu PCB, a nie narożników obudowy.
            if effective_post_xy and (
                (pcb_mount == "Wsuwana płytka w słupki" and bool(vars_["slide_posts_auto"].get()))
                or (pcb_mount in ["Słupki z otworami", "Słupki z otworem + tylna podpora", "Słupki z otworem + tylne zatrzaski"] and bool(vars_["hole_posts_auto"].get()))
            ):
                if hasattr(app, "post_position_mode"):
                    app.post_position_mode.set("ręczne XY")
                for key, (px, py) in effective_post_xy.items():
                    app.set_entry_value(f"post_{key}_x", px)
                    app.set_entry_value(f"post_{key}_y", py)
            elif hasattr(app, "post_position_mode"):
                app.post_position_mode.set("auto narożniki")

            app.set_entry_value("body_post_slot_w", effective_slot_w)
            app.set_entry_value("body_post_slot_h", effective_slot_h)
            app.set_entry_value("body_post_slot_depth", effective_slot_depth)
            app.set_entry_value("body_post_slot_wall", 1.4)
            app.set_entry_value("pcb_clip_clearance", 0.3)
            app.set_entry_value("pcb_clip_lip_len", 2.4)
            app.set_entry_value("pcb_clip_lip_th", 1.2)
            app.set_entry_value("pcb_clip_lip_w", 5.0)

            if hasattr(app, "pcb_board_enabled_var"):
                app.pcb_board_enabled_var.set(1 if pcb_mount != "Bez mocowania" else 0)
            if hasattr(app, "pcb_edge_holder_enabled_var"):
                app.pcb_edge_holder_enabled_var.set(1 if pcb_uses_edge else 0)
            if hasattr(app, "pcb_edge_holder_2_enabled_var"):
                app.pcb_edge_holder_2_enabled_var.set(1 if pcb_uses_edge else 0)
            if hasattr(app, "pcb_edge_holder_side"):
                app.pcb_edge_holder_side.set("front")
            pcb_round_d = min(v["board_w"], v["board_l"]) if round_case else None
            pcb_w_value = pcb_round_d if round_case else v["board_w"]
            pcb_l_value = pcb_round_d if round_case else v["board_l"]
            app.set_entry_value("pcb_board_x", 0)
            app.set_entry_value("pcb_board_y", v.get("pcb_y_offset", 0.0))
            app.set_entry_value("pcb_board_w", pcb_w_value)
            app.set_entry_value("pcb_board_h", pcb_l_value)
            app.set_entry_value("pcb_board_l", pcb_l_value)
            app.set_entry_value("pcb_board_th", v["board_th"])
            app.set_entry_value("pcb_post_edge_margin", parse_mm("pcb_post_edge_margin", 5))
            # FIX256A: ustawienia miejsca na płaski LiPo pod PCB.
            if bool(vars_.get("battery_lipo_enabled_wizard", tk.BooleanVar(value=False)).get()):
                app.set_entry_value("battery_lipo_enabled", 1)
                app.set_entry_value("battery_lipo_w", parse_mm("battery_lipo_w_wizard", 35))
                app.set_entry_value("battery_lipo_l", parse_mm("battery_lipo_l_wizard", 50))
                app.set_entry_value("battery_lipo_h", parse_mm("battery_lipo_h_wizard", 6))
                app.set_entry_value("battery_lipo_clearance", parse_mm("battery_lipo_clearance_wizard", 0.8))
                app.set_entry_value("battery_lipo_x", parse_mm("battery_lipo_x_wizard", 0))
                app.set_entry_value("battery_lipo_y", parse_mm("battery_lipo_y_wizard", 0))
                lipo_pocket_on = bool(vars_.get("battery_lipo_pocket_enabled_wizard", tk.BooleanVar(value=False)).get())
                app.set_entry_value("battery_lipo_auto_raise_pcb", 1 if bool(vars_.get("battery_lipo_auto_raise_pcb_wizard", tk.BooleanVar(value=True)).get()) else 0)
                app.set_entry_value("battery_lipo_tray_enabled", 1 if (bool(vars_.get("battery_lipo_tray_enabled_wizard", tk.BooleanVar(value=True)).get()) and not lipo_pocket_on) else 0)
                app.set_entry_value("battery_lipo_tray_wall", parse_mm("battery_lipo_tray_wall_wizard", 1.2))
                app.set_entry_value("battery_lipo_tray_h", parse_mm("battery_lipo_tray_h_wizard", 1.2))
                app.set_entry_value("battery_lipo_tray_gap", parse_mm("battery_lipo_tray_gap_wizard", 0.6))
                app.set_entry_value("battery_lipo_tray_end_stops", 1 if bool(vars_.get("battery_lipo_tray_end_stops_wizard", tk.BooleanVar(value=True)).get()) else 0)
                app.set_entry_value("battery_lipo_wire_channel", 1 if bool(vars_.get("battery_lipo_wire_channel_wizard", tk.BooleanVar(value=False)).get()) else 0)
                app.set_entry_value("battery_lipo_wire_channel_side", str(vars_.get("battery_lipo_wire_channel_side_wizard", tk.StringVar(value="BACK")).get()).strip().upper())
                app.set_entry_value("battery_lipo_wire_channel_w", parse_mm("battery_lipo_wire_channel_w_wizard", 6))
                app.set_entry_value("battery_lipo_pocket_enabled", 1 if lipo_pocket_on else 0)
                app.set_entry_value("battery_lipo_pocket_wall", parse_mm("battery_lipo_pocket_wall_wizard", 3.0))
                app.set_entry_value("battery_lipo_pocket_h", parse_mm("battery_lipo_pocket_h_wizard", 8.0))
                app.set_entry_value("battery_lipo_pocket_gap", parse_mm("battery_lipo_pocket_gap_wizard", 0.6))
                app.set_entry_value("battery_lipo_pocket_wire_holes", 1 if bool(vars_.get("battery_lipo_pocket_wire_holes_wizard", tk.BooleanVar(value=False)).get()) else 0)
                app.set_entry_value("battery_lipo_pocket_wire_hole_side", str(vars_.get("battery_lipo_pocket_wire_hole_side_wizard", tk.StringVar(value="LEFT")).get()).strip().upper())
                app.set_entry_value("battery_lipo_pocket_wire_hole_d", parse_mm("battery_lipo_pocket_wire_hole_d_wizard", 2.2))
                app.set_entry_value("battery_lipo_pocket_wire_hole_spacing", parse_mm("battery_lipo_pocket_wire_hole_spacing_wizard", 6.0))
                app.set_entry_value("battery_lipo_hatch_enabled", 1 if bool(vars_.get("battery_lipo_hatch_enabled_wizard", tk.BooleanVar(value=False)).get()) else 0)
                app.set_entry_value("battery_lipo_hatch_screw_enabled", 1 if bool(vars_.get("battery_lipo_hatch_screw_enabled_wizard", tk.BooleanVar(value=True)).get()) else 0)
            else:
                app.set_entry_value("battery_lipo_enabled", 0)
                app.set_entry_value("battery_lipo_pocket_enabled", 0)
                app.set_entry_value("battery_lipo_hatch_enabled", 0)
            app.set_entry_value("pcb_board_z", max(effective_post_h, 3))  # FIX250M: Z PCB liczony jako wysokość nad wewnętrznym dnem, tak jak słupki
            holder_ref_w = pcb_w_value if round_case else v["board_w"]
            holder_ref_l = pcb_l_value if round_case else v["board_l"]
            app.set_entry_value("pcb_edge_holder_len", min(max(holder_ref_w * 0.35, 18), 35))
            app.set_entry_value("pcb_edge_holder_depth", 5)
            app.set_entry_value("pcb_edge_holder_slot_h", max(v["board_th"] + v["clearance"], 1.8))
            app.set_entry_value("pcb_edge_holder_wall", 1.4)
            app.set_entry_value("pcb_edge_holder_lip", 1.8 if pcb_mount == "Zatrzaski/klipsy krawędziowe" else 1.0)
            app.set_entry_value("pcb_edge_holder_1_x", -min(holder_ref_w / 4, 22))
            app.set_entry_value("pcb_edge_holder_2_x", min(holder_ref_w / 4, 22))
            app.set_entry_value("pcb_edge_holder_1_y", -holder_ref_l / 2 + 6)
            app.set_entry_value("pcb_edge_holder_2_y", -holder_ref_l / 2 + 6)

            if hasattr(app, "internal_dividers_enabled_var"):
                app.internal_dividers_enabled_var.set(1 if vars_["dividers"].get() else 0)
            if vars_["dividers"].get():
                app.set_entry_value("internal_dividers_x", 2)
                app.set_entry_value("internal_dividers_y", 1)
                app.set_entry_value("internal_divider_th", 1.8)
                app.set_entry_value("internal_divider_h", max(v["case_h"] - v["bottom"] - 6, 8))
                app.set_entry_value("internal_divider_margin", 5)

            z_mid = max(v["case_h"] / 2.0, 8)
            if not round_case:
                if vars_["usb_c"].get():
                    for idx, total, w, x, y, z in wizard_instances("usb_c", "usb_c_wall", "usb_c_x", "usb_c_z", z_mid, 18):
                        suffix = "" if total <= 1 else f" {idx + 1}"
                        append_library_preset(
                            "usb_c", idx, USB_C_PRESET, wall=w, x=x, y=y, z=z,
                            instance_suffix=suffix,
                        )
                if vars_["micro_usb"].get():
                    for idx, total, w, x, y, z in wizard_instances("micro_usb", "micro_usb_wall", "micro_usb_x", "micro_usb_z", z_mid, 14):
                        suffix = "" if total <= 1 else f" {idx + 1}"
                        append_library_preset(
                            "micro_usb", idx, MICRO_USB_PRESET, wall=w, x=x, y=y, z=z,
                            instance_suffix=suffix,
                        )
                if vars_["power"].get():
                    for idx, total, w, x, y, z in wizard_instances("power", "power_wall", "power_x", "power_z", z_mid, 16):
                        wizard_holes.append(make_hole(count_suffix("Zasilanie DC", idx, total), w, "circle", x, y, z, 8, 8, 0))
                if vars_["ethernet"].get():
                    for idx, total, w, x, y, z in wizard_instances("ethernet", "ethernet_wall", "ethernet_x", "ethernet_z", z_mid + 1, 24):
                        wizard_holes.append(make_hole(count_suffix("RJ45", idx, total), w, "rj45", x, y, z, 16, 14, 1.2))
                if vars_["db9"].get():
                    for idx, total, w, db9_x, db9_y, db9_z in wizard_instances("db9", "db9_wall", "db9_x", "db9_z", z_mid, 48):
                        suffix = "" if total <= 1 else f" {idx + 1}"
                        append_library_preset(
                            "db9", idx, DB9_PRESET, wall=w, x=db9_x, y=db9_y, z=db9_z,
                            instance_suffix=suffix,
                        )
                if vars_["cable"].get():
                    for idx, total, w, x, y, z in wizard_instances("cable", "cable_wall", "cable_x", "cable_z", max(z_mid - 2, 7), 16):
                        wizard_holes.append(make_hole(count_suffix("Przepust przewodu", idx, total), w, "rounded", x, y, z, 12, 6, 2.0))
                if vars_["switch_rect"].get():
                    for idx, total, w, x, y, z in wizard_instances("switch_rect", "switch_wall", "switch_x", "switch_z", z_mid, 20):
                        wizard_holes.append(make_hole(count_suffix("Przełącznik", idx, total), w, "rounded", x, y, z, 13, 8, 1.2))
                if vars_["front_panel"].get():
                    if hasattr(app, "front_panel_enabled_var"):
                        app.front_panel_enabled_var.set(1)
                    if hasattr(app, "front_panel_mount_mode"):
                        app.front_panel_mount_mode.set(vars_["front_panel_mount"].get())
                    # FIX251S: auto szerokość panelu musi objąć PCB/wolny środek,
                    # a nie być sztucznie ograniczona do case_w-16.
                    front_auto_w = min(max(v["board_w"] + 4.0, v.get("front_panel_center_relief_w", v["board_w"] + 4.0), 30.0), max(v["case_w"] - v.get("wall_left", v["wall"]) - v.get("wall_right", v["wall"]), 10.0))
                    front_panel_w = parse_auto_mm("front_panel_w_wizard", front_auto_w)
                    front_panel_h = parse_auto_mm("front_panel_h_wizard", min(v["case_h"] - 8, 24))
                    front_panel_x = parse_pos_mm("front_panel_x_wizard", 0)
                    front_panel_z = parse_pos_mm("front_panel_z_wizard", z_mid)
                    try:
                        raw_front_z = str(vars_["front_panel_z_wizard"].get()).strip().lower().replace(",", ".")
                        if str(vars_["panel_z_mode_wizard"].get()).strip().lower().startswith("d") and raw_front_z not in ("", "środek", "srodek", "center", "centre", "auto"):
                            front_panel_z = float(raw_front_z) + front_panel_h / 2.0
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    app.set_entry_value("front_panel_w", front_panel_w)
                    app.set_entry_value("front_panel_h", front_panel_h)
                    app.set_entry_value("front_panel_z", front_panel_z)
                    app.set_entry_value("front_panel_x", front_panel_x)
                    app.set_entry_value("front_slide_pocket_w", max(front_panel_w, v.get("front_panel_center_relief_w", front_panel_w)))
                    app.set_entry_value("front_slide_pocket_h", front_panel_h)
                    app.set_entry_value("front_slide_pocket_x", front_panel_x)
                    front_slide_geom = slide_panel_vertical_geometry(front_panel_z, front_panel_h)
                    app.set_entry_value("front_slide_pocket_z", front_slide_geom.pocket_start_z)
                    app.set_entry_value("front_slide_stop_w", max(front_panel_w, v.get("front_panel_center_relief_w", front_panel_w)))
                if vars_["back_panel"].get():
                    if hasattr(app, "back_panel_enabled_var"):
                        app.back_panel_enabled_var.set(1)
                    if hasattr(app, "back_panel_mount_mode"):
                        app.back_panel_mount_mode.set(vars_["back_panel_mount"].get())
                    # FIX251S: auto szerokość panelu BACK też dopasowuje się do PCB/wolnego środka.
                    back_auto_w = min(max(v["board_w"] + 4.0, v.get("back_panel_center_relief_w", v["board_w"] + 4.0), 30.0), max(v["case_w"] - v.get("wall_left", v["wall"]) - v.get("wall_right", v["wall"]), 10.0))
                    back_panel_w = parse_auto_mm("back_panel_w_wizard", back_auto_w)
                    back_panel_h = parse_auto_mm("back_panel_h_wizard", min(v["case_h"] - 8, 24))
                    back_panel_x = parse_pos_mm("back_panel_x_wizard", 0)
                    back_panel_z = parse_pos_mm("back_panel_z_wizard", z_mid)
                    try:
                        raw_back_z = str(vars_["back_panel_z_wizard"].get()).strip().lower().replace(",", ".")
                        if str(vars_["panel_z_mode_wizard"].get()).strip().lower().startswith("d") and raw_back_z not in ("", "środek", "srodek", "center", "centre", "auto"):
                            back_panel_z = float(raw_back_z) + back_panel_h / 2.0
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    app.set_entry_value("back_panel_w", back_panel_w)
                    app.set_entry_value("back_panel_h", back_panel_h)
                    app.set_entry_value("back_panel_z", back_panel_z)
                    app.set_entry_value("back_panel_x", back_panel_x)
                    app.set_entry_value("back_slide_pocket_w", max(back_panel_w, v.get("back_panel_center_relief_w", back_panel_w)))
                    app.set_entry_value("back_slide_pocket_h", back_panel_h)
                    app.set_entry_value("back_slide_pocket_x", back_panel_x)
                    back_slide_geom = slide_panel_vertical_geometry(back_panel_z, back_panel_h)
                    app.set_entry_value("back_slide_pocket_z", back_slide_geom.pocket_start_z)
                    app.set_entry_value("back_slide_stop_w", max(back_panel_w, v.get("back_panel_center_relief_w", back_panel_w)))
                if hasattr(app, "panel_slide_lid_lock_var"):
                    slide_panel = (
                        (vars_["front_panel"].get() and vars_["front_panel_mount"].get() == "wsuwany od góry")
                        or (vars_["back_panel"].get() and vars_["back_panel_mount"].get() == "wsuwany od góry")
                    )
                    app.panel_slide_lid_lock_var.set(1 if slide_panel else 0)
                app.set_entry_value("panel_clearance", max(v.get("panel_clearance", parse_mm("panel_clearance_wizard", 0.35)), 0.0))
                # FIX255C: ustawienia wypustek wciskanych z kreatora.
                # W geometrii FIX255A/B wypustki są układane w ramce panelu, poza przelotowym wycięciem body.
                wizard_tab_count_raw = parse_mm("panel_press_tab_count_wizard", 4)
                wizard_tab_count = 0 if wizard_tab_count_raw <= 0 else (4 if wizard_tab_count_raw >= 3 else 2)
                wizard_tabs_enabled = wizard_tab_count > 0
                app.set_entry_value("panel_press_tabs_enabled", 1 if wizard_tabs_enabled else 0)
                app.set_entry_value("panel_press_tab_count", wizard_tab_count)
                app.set_entry_value("panel_press_tab_w", max(parse_mm("panel_press_tab_w_wizard", 2.4), 0.4))
                app.set_entry_value("panel_press_tab_h", max(parse_mm("panel_press_tab_h_wizard", 2.4), 0.4))
                app.set_entry_value("panel_press_tab_depth", max(parse_mm("panel_press_tab_depth_wizard", 1.2), 0.3))
                app.set_entry_value("panel_press_tab_clearance", max(parse_mm("panel_press_tab_clearance_wizard", 0.25), 0.0))
                app.set_entry_value("front_panel_center_relief_w", max(v.get("front_panel_center_relief_w", v["board_w"] + 4.0), 0.0))
                app.set_entry_value("back_panel_center_relief_w", max(v.get("back_panel_center_relief_w", v["board_w"] + 4.0), 0.0))
                if hasattr(app, "front_panel_near_pcb_var"):
                    app.front_panel_near_pcb_var.set(1 if v.get("front_panel_near_pcb", False) else 0)
                if hasattr(app, "back_panel_near_pcb_var"):
                    app.back_panel_near_pcb_var.set(1 if v.get("back_panel_near_pcb", False) else 0)
                app.set_entry_value("panel_rail_w", 2.2 if vars_["material"].get() != "PLA" else 2.0)
                if vars_["vent_side"].get():
                    vent_wall = wall_value("vent_side_wall", "left")
                    vent_preset = str(vars_["vent_side_preset_wizard"].get() or DEFAULT_VENT_SIDE_PRESET)
                    try:
                        vent_w, _vent_h = ventilation_preset_envelope(vent_preset, service=wizard2_preset_service)
                    except Exception:
                        vent_preset = DEFAULT_VENT_SIDE_PRESET
                        vent_w, _vent_h = ventilation_preset_envelope(vent_preset, service=wizard2_preset_service)
                    vent_total = start_count("vent_side")
                    spacing = max(float(vent_w) + max(parse_mm("wizard2_collision_margin", 2.0), 0.0) + 2.0, 18.0)
                    base_u = parse_pos_mm("vent_side_x", 0.0)
                    base_v = parse_pos_mm("vent_side_z", z_mid)
                    for set_idx, set_du in enumerate(spread_offsets(vent_total, spacing)):
                        suffix = "" if vent_total <= 1 else f" {set_idx + 1}"
                        eff_wall, center_u, center_v = _layout_local_position("vent_side", set_idx, vent_wall, base_u + set_du, base_v)
                        hx, hy, hz = local_to_project(eff_wall, center_u, center_v)
                        append_library_preset(
                            "vent_side", set_idx, vent_preset, wall=eff_wall, x=hx, y=hy, z=hz,
                            instance_suffix=suffix,
                        )
                if vars_["decor_side"].get():
                    decor_wall = wall_value("decor_side_wall", "right")
                    decor_preset = str(vars_["decor_side_preset_wizard"].get() or DEFAULT_DECOR_SIDE_PRESET)
                    try:
                        decor_w, _decor_h = decorative_preset_envelope(decor_preset, service=wizard2_preset_service)
                    except Exception:
                        decor_preset = DEFAULT_DECOR_SIDE_PRESET
                        decor_w, _decor_h = decorative_preset_envelope(decor_preset, service=wizard2_preset_service)
                    decor_total = start_count("decor_side")
                    spacing = max(float(decor_w) + max(parse_mm("wizard2_collision_margin", 2.0), 0.0) + 2.0, 18.0)
                    base_u = parse_pos_mm("decor_side_x", 0.0)
                    base_v = parse_pos_mm("decor_side_z", z_mid)
                    for set_idx, set_du in enumerate(spread_offsets(decor_total, spacing)):
                        suffix = "" if decor_total <= 1 else f" {set_idx + 1}"
                        eff_wall, center_u, center_v = _layout_local_position("decor_side", set_idx, decor_wall, base_u + set_du, base_v)
                        hx, hy, hz = local_to_project(eff_wall, center_u, center_v)
                        append_library_preset(
                            "decor_side", set_idx, decor_preset, wall=eff_wall, x=hx, y=hy, z=hz,
                            instance_suffix=suffix,
                        )
            if vars_["led"].get():
                for idx, total, w, x, y, z in wizard_instances("led", "led_wall", "led_x", "led_y", 0, 10):
                    wizard_holes.append(make_hole(count_suffix("LED 5 mm", idx, total), w, "circle", x, y, z, 5.2, 5.2, 0))
            if vars_["lightpipe"].get():
                for idx, total, w, x, y, z in wizard_instances("lightpipe", "lightpipe_wall", "lightpipe_x", "lightpipe_y", 0, 18):
                    suffix = "" if total <= 1 else f" {idx + 1}"
                    append_library_preset(
                        "lightpipe", idx, LIGHTPIPE_PRESET, wall=w, x=x, y=y, z=z,
                        instance_suffix=suffix,
                        lightpipe_clearance_side=float(v.get("lightpipe_clearance_side", 0.25)),
                    )
            if vars_["button"].get():
                for idx, total, w, x, y, z in wizard_instances("button", "button_wall", "button_x", "button_y", 0, 14):
                    wizard_holes.append(make_hole(count_suffix("Przycisk 6 mm", idx, total), w, "circle", x, y, z, 6.2, 6.2, 0))
            if vars_["vent_lid"].get():
                vent_preset = str(vars_["vent_lid_preset_wizard"].get() or DEFAULT_VENT_LID_PRESET)
                try:
                    vent_w, _vent_h = ventilation_preset_envelope(vent_preset, service=wizard2_preset_service)
                except Exception:
                    vent_preset = DEFAULT_VENT_LID_PRESET
                    vent_w, _vent_h = ventilation_preset_envelope(vent_preset, service=wizard2_preset_service)
                vent_total = start_count("vent_lid")
                spacing = max(float(vent_w) + max(parse_mm("wizard2_collision_margin", 2.0), 0.0) + 2.0, 18.0)
                base_u = parse_pos_mm("vent_lid_x", 0.0)
                base_v = parse_pos_mm("vent_lid_y", 0.0)
                for set_idx, set_du in enumerate(spread_offsets(vent_total, spacing)):
                    suffix = "" if vent_total <= 1 else f" {set_idx + 1}"
                    eff_wall, center_u, center_v = _layout_local_position("vent_lid", set_idx, "lid", base_u + set_du, base_v)
                    hx, hy, hz = local_to_project(eff_wall, center_u, center_v)
                    append_library_preset(
                        "vent_lid", set_idx, vent_preset, wall=eff_wall, x=hx, y=hy, z=hz,
                        instance_suffix=suffix,
                    )
            if vars_["decor_lid"].get():
                decor_preset = str(vars_["decor_lid_preset_wizard"].get() or DEFAULT_DECOR_LID_PRESET)
                try:
                    decor_w, _decor_h = decorative_preset_envelope(decor_preset, service=wizard2_preset_service)
                except Exception:
                    decor_preset = DEFAULT_DECOR_LID_PRESET
                    decor_w, _decor_h = decorative_preset_envelope(decor_preset, service=wizard2_preset_service)
                decor_total = start_count("decor_lid")
                spacing = max(float(decor_w) + max(parse_mm("wizard2_collision_margin", 2.0), 0.0) + 2.0, 18.0)
                base_u = parse_pos_mm("decor_lid_x", 0.0)
                base_v = parse_pos_mm("decor_lid_y", 0.0)
                for set_idx, set_du in enumerate(spread_offsets(decor_total, spacing)):
                    suffix = "" if decor_total <= 1 else f" {set_idx + 1}"
                    eff_wall, center_u, center_v = _layout_local_position("decor_lid", set_idx, "lid", base_u + set_du, base_v)
                    hx, hy, hz = local_to_project(eff_wall, center_u, center_v)
                    append_library_preset(
                        "decor_lid", set_idx, decor_preset, wall=eff_wall, x=hx, y=hy, z=hz,
                        instance_suffix=suffix,
                    )

            # A38: gotowy zestaw wykorzystuje dokładnie te presety, które główna
            # biblioteka oznacza case_kit_role. LEFT i RIGHT instancjonują ten sam
            # komponent SIDE, ale mają własne instance_id/group_id/kotwicę.
            if not round_case and any(bool(vars_[key].get()) for key in ("theme_lid", "theme_front", "theme_back", "theme_left", "theme_right")):
                theme_name = str(vars_["theme_kit_name_wizard"].get() or DEFAULT_CASE_THEME_KIT)
                theme_components = case_theme_kit_components(theme_name, service=wizard2_preset_service)
                theme_apply_specs = (
                    ("theme_lid", "lid", "lid", "theme_lid_x", "theme_lid_y", 0.0),
                    ("theme_front", "front", "front", "theme_front_x", "theme_front_z", z_mid),
                    ("theme_back", "back", "back", "theme_back_x", "theme_back_z", z_mid),
                    ("theme_left", "side", "left", "theme_left_x", "theme_left_z", z_mid),
                    ("theme_right", "side", "right", "theme_right_x", "theme_right_z", z_mid),
                )
                for feature_key, role, surface, u_key, v_key, default_v in theme_apply_specs:
                    if not bool(vars_[feature_key].get()):
                        continue
                    preset_name = theme_components.get(role, "")
                    if not preset_name:
                        continue
                    base_u = parse_pos_mm(u_key, 0.0)
                    base_v = parse_pos_mm(v_key, default_v)
                    eff_wall, center_u, center_v = _layout_local_position(feature_key, 0, surface, base_u, base_v)
                    hx, hy, hz = local_to_project(eff_wall, center_u, center_v)
                    append_library_preset(
                        feature_key, 0, preset_name, wall=eff_wall, x=hx, y=hy, z=hz,
                        instance_suffix=f" [{theme_name}]",
                    )

            if vars_["sensor_holes"].get():
                sensor_total = start_count("sensor_holes")
                for set_idx, set_du in enumerate(spread_offsets(sensor_total, 32)):
                    set_suffix = "" if sensor_total <= 1 else f" zestaw {set_idx + 1}"
                    eff_wall, center_u, center_v = _layout_local_position("sensor_holes", set_idx, "lid", set_du, 18.0)
                    for i, rel_u in enumerate([-10, 0, 10]):
                        hx, hy, hz = local_to_project(eff_wall, center_u + rel_u, center_v)
                        wizard_holes.append(make_hole(f"Otwór czujnika {i + 1}{set_suffix}", eff_wall, "circle", hx, hy, hz, 4, 4, 0))
            if vars_["mounting_holes"].get():
                mx = max(v["case_w"] / 2 - 12, 8)
                my = max(v["case_l"] / 2 - 12, 8)
                for set_idx, set_dx in enumerate(spread_offsets(start_count("mounting_holes"), 8)):
                    set_suffix = "" if start_count("mounting_holes") <= 1 else f" zestaw {set_idx + 1}"
                    for name, x, y in [("Montaż FL", -mx, -my), ("Montaż FR", mx, -my), ("Montaż BL", -mx, my), ("Montaż BR", mx, my)]:
                        wizard_holes.append(make_hole(f"{name}{set_suffix}", "bottom", "circle", x + set_dx, y, 0, 4.2, 4.2, 0))
            if vars_["oled"].get():
                oled_wall = wall_value("oled_wall", "lid")
                selected_display_preset = str(vars_["display_preset_wizard"].get() or DEFAULT_DISPLAY_PRESET)
                try:
                    display_spec = display_geometry(selected_display_preset, service=wizard2_preset_service)
                except Exception:
                    selected_display_preset = DEFAULT_DISPLAY_PRESET
                    display_spec = display_geometry(selected_display_preset, service=wizard2_preset_service)
                if oled_wall == "lid" and start_count("oled") == 1:
                    # Dedykowany system TFT/LID nadal tworzy kieszeń i słupki CaseLab,
                    # ale samo aktywne okno pochodzi już z biblioteki presetów.
                    if hasattr(app, "lid_display_enabled_var"):
                        app.lid_display_enabled_var.set(1)
                    _disp_wall, _disp_u, _disp_v = _layout_local_position(
                        "oled", 0, "lid", parse_pos_mm("oled_x", 0), parse_pos_mm("oled_y", 0)
                    )
                    # A27: pozycja zaakceptowana przez planer jest środkiem CAŁEGO
                    # zespołu wyświetlacza. Główny CaseLab ma osobne pola dla okna,
                    # kieszeni/ramki, słupków i ramki wciskanej, więc ustawiamy je
                    # atomowo z jednej definicji zamiast zostawiać część w (0,0).
                    display_params = lid_display_project_params(
                        display_spec,
                        x=_disp_u,
                        y=_disp_v,
                        bezel_fit_clearance=float(v.get("bezel_fit_clearance_side", 0.25)),
                    )
                    display_bridge_expectation = DisplayBridgeExpectation(
                        preset_name=selected_display_preset,
                        params=dict(display_params),
                        enabled=True,
                    )
                    for _key, _value in display_params.items():
                        try:
                            app.set_entry_value(_key, _value)
                        except Exception:
                            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    if hasattr(app, "lid_display_bezel_follow_window_var"):
                        app.lid_display_bezel_follow_window_var.set(1)
                else:
                    # Dla wielu ekranów lub ściany innej niż LID wstawiamy
                    # bezpośrednio wskazany preset biblioteczny jako zwykłe okno.
                    for idx, total, w, x, y, z in wizard_instances("oled", "oled_wall", "oled_x", "oled_y", z_mid, 38):
                        suffix = "" if total <= 1 else f" {idx + 1}"
                        append_library_preset(
                            "oled", idx, selected_display_preset, wall=w, x=x, y=y, z=z,
                            instance_suffix=suffix,
                        )
            # R4.3: publikacja wszystkich jawnych elementów Wizard2 jednym
            # impulsem state-change. Theme-kity działają dalej na tym samym
            # publicznym ProjectState i mogą dołożyć własne rekordy.
            app.project_controller.replace_model_collection(
                "holes", wizard_holes, app=app, source="wizard2:generated_holes"
            )

            # A47: Kreator deleguje do tego samego adaptera co główna zakładka.
            # Dzięki temu WOOD/HI-FI oraz RIVETED mają jeden format metadanych
            # i nie tworzymy drugiej kopii geometrii w Kreatorze 2.0.
            _universal_selection = current_universal_theme_selection()
            # A50C: jeden stan LID dla Kreatora, projektu i eksportu, niezależny
            # od tego, czy użytkownik włączył nadrzędny motyw A47.
            _tilt_sync = {
                "tilting_display_enabled_var": bool(vars_["tilting_display_enabled_wizard"].get()),
                "tilting_display_source_var": "TFT Z PROJEKTU",
                "tilting_display_auto_fit_var": bool(vars_["tilting_display_auto_fit_wizard"].get()),
                "tilting_display_mode_var": str(vars_["tilting_display_mode_wizard"].get()),
                "tilting_display_angle_var": vars_["tilting_display_angle_wizard"].get(),
                "tilting_display_position_var": str(vars_["tilting_display_position_wizard"].get()),
                "tilting_display_window_w_var": vars_["tilting_display_window_w_wizard"].get(),
                "tilting_display_window_h_var": vars_["tilting_display_window_h_wizard"].get(),
                "tilting_display_panel_margin_var": vars_["tilting_display_panel_margin_wizard"].get(),
                "tilting_display_panel_thickness_var": vars_["tilting_display_panel_thickness_wizard"].get(),
                "tilting_display_support_width_var": vars_["tilting_display_support_width_wizard"].get(),
                "tilting_display_cable_slot_w_var": vars_["tilting_display_cable_slot_w_wizard"].get(),
                "tilting_display_cable_slot_h_var": vars_["tilting_display_cable_slot_h_wizard"].get(),
                "tilting_display_lock_notch_var": bool(vars_["tilting_display_lock_notch_wizard"].get()),
                "tilting_display_hinge_pin_d_var": vars_["tilting_display_hinge_pin_d_wizard"].get(),
                "tilting_display_hinge_clearance_var": vars_["tilting_display_hinge_clearance_wizard"].get(),
                "tilting_display_mount_hole_d_var": vars_["tilting_display_mount_hole_d_wizard"].get(),
                "tilting_display_mount_mode_var": str(vars_["tilting_display_mount_mode_wizard"].get()),
                "tilting_display_retainer_thickness_var": vars_["tilting_display_retainer_thickness_wizard"].get(),
                "tilting_display_retainer_screw_d_var": vars_["tilting_display_retainer_screw_d_wizard"].get(),
                "tilting_display_retainer_clearance_var": vars_["tilting_display_retainer_clearance_wizard"].get(),
                "tilting_display_retainer_overlap_var": vars_["tilting_display_retainer_overlap_wizard"].get(),
                "tilting_display_pcb_clearance_var": vars_["tilting_display_pcb_clearance_wizard"].get(),
                "tilting_display_locator_enabled_var": bool(vars_["tilting_display_locator_enabled_wizard"].get()),
                "tilting_display_locator_clearance_var": vars_["tilting_display_locator_clearance_wizard"].get(),
                "tilting_display_strain_relief_enabled_var": bool(vars_["tilting_display_strain_relief_enabled_wizard"].get()),
                "tilting_display_lid_integration_mode_var": str(vars_["tilting_display_lid_integration_mode_wizard"].get()),
                "tilting_display_lid_flush_gap_var": vars_["tilting_display_lid_flush_gap_wizard"].get(),
                "tilting_display_hinge_motion_clearance_var": vars_["tilting_display_hinge_motion_clearance_wizard"].get(),
            }
            for _attr, _value in _tilt_sync.items():
                _target = getattr(app, _attr, None)
                if _target is not None:
                    try: _target.set(_value)
                    except Exception:  # noqa: E722
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            if _universal_selection["enabled"]:
                _ok = app.apply_universal_enclosure_theme(
                    theme_name=_universal_selection["theme"],
                    variant_name=_universal_selection["variant"],
                    surfaces=_universal_selection["surfaces"],
                    push_undo=False, refresh=False, wizard_owned=True, silent=True,
                )
                if not _ok:
                    raise RuntimeError(
                        "Motyw obudowy: " + str(getattr(app, "_last_universal_theme_error", "nie udało się zastosować motywu"))
                    )
            else:
                # Zgodność z projektem utworzonym w A46: jeżeli jego migawka
                # miała aktywny RIVETED, odtwarzamy go dawną ścieżką bez UI.
                _riveted_selection = normalize_riveted_crate_selection({key: var.get() for key, var in vars_.items()})
                if _riveted_selection["enabled"]:
                    _ok = app.apply_riveted_crate_theme_kit(
                        profile_name=_riveted_selection["profile"],
                        skin_walls=_riveted_selection["walls"],
                        components=_riveted_selection["components"],
                        target_body=_riveted_selection["target_body"],
                        target_lid=_riveted_selection["target_lid"],
                        push_undo=False, refresh=False, wizard_owned=True, silent=True,
                    )
                    if not _ok:
                        raise RuntimeError(
                            "RIVETED CRATE A46 legacy: " + str(getattr(app, "_last_riveted_theme_error", "nie udało się zastosować profilu"))
                        )

            # A32/R4.3: nie mutujemy rekordów modelu przez alias z UI.
            # Budujemy finalną migawkę, oznaczamy rekordy kreatora na kopiach i
            # atomowo publikujemy ją przez ProjectController.
            final_wizard_holes = []
            for _row in app.holes:
                _owned = deepcopy(dict(_row))
                _owned[WIZARD2_OWNED_FIELD] = True
                final_wizard_holes.append(_owned)
            if preserved_manual_holes:
                final_wizard_holes.extend(deepcopy(preserved_manual_holes))
            app.project_controller.replace_model_collection(
                "holes", final_wizard_holes, app=app, source="wizard2:final_holes"
            )

            labels = []
            if vars_["text_label"].get():
                base_text = vars_["text_label_text"].get().strip() or vars_["title"].get().strip() or "CASE"
                text_default_z = 10 if wall_value("text_label_wall", "lid") not in ("lid", "bottom") else 0
                for idx, total, text_wall, tx, ty, tz in wizard_instances("text_label", "text_label_wall", "text_label_x", "text_label_y", text_default_z, 24):
                    labels.append({
                        "text": base_text if total <= 1 else f"{base_text} {idx + 1}",
                        "wall": text_wall,
                        "mode": "engraved",
                        "x": tx,
                        "y": ty,
                        "z": tz,
                        "size": 6,
                        "depth": 0.6,
                        "rotate": 0,
                        "font": "Liberation Sans",
                        "align": "center",
                        "locked": False,
                        "enabled": True,
                    })
            if vars_["io_labels"].get() and not round_case:
                if vars_["usb_c"].get():
                    for idx, total, w, x, y, z in wizard_instances("usb_c", "usb_c_wall", "usb_c_x", "usb_c_z", z_mid, 18):
                        z = max(z - 8, 5) if w not in ("lid", "bottom") else z
                        labels.append({"text": count_suffix("USB-C", idx, total), "wall": w, "mode": "engraved", "x": x, "y": y, "z": z, "size": 4, "depth": 0.5, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False, "enabled": True})
                if vars_["power"].get():
                    for idx, total, w, x, y, z in wizard_instances("power", "power_wall", "power_x", "power_z", z_mid, 16):
                        z = max(z - 8, 5) if w not in ("lid", "bottom") else z
                        labels.append({"text": count_suffix("DC", idx, total), "wall": w, "mode": "engraved", "x": x, "y": y, "z": z, "size": 4, "depth": 0.5, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False, "enabled": True})
                if vars_["ethernet"].get():
                    for idx, total, w, x, y, z in wizard_instances("ethernet", "ethernet_wall", "ethernet_x", "ethernet_z", z_mid + 1, 24):
                        z = max(z - 10, 5) if w not in ("lid", "bottom") else z
                        labels.append({"text": count_suffix("LAN", idx, total), "wall": w, "mode": "engraved", "x": x, "y": y, "z": z, "size": 4, "depth": 0.5, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False, "enabled": True})
                if vars_["db9"].get():
                    for idx, total, w, x, y, z in wizard_instances("db9", "db9_wall", "db9_x", "db9_z", z_mid, 48):
                        z = max(z - 10, 5) if w not in ("lid", "bottom") else z
                        labels.append({"text": count_suffix("DB9", idx, total), "wall": w, "mode": "engraved", "x": x, "y": y, "z": z, "size": 4, "depth": 0.5, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False, "enabled": True})
                if vars_["switch_rect"].get():
                    for idx, total, w, x, y, z in wizard_instances("switch_rect", "switch_wall", "switch_x", "switch_z", z_mid, 20):
                        x = x + 22; z = max(z - 8, 5) if w not in ("lid", "bottom") else z
                        labels.append({"text": count_suffix("ON/OFF", idx, total), "wall": w, "mode": "engraved", "x": x, "y": y, "z": z, "size": 3.8, "depth": 0.5, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False, "enabled": True})
            for _row in labels:
                _row[WIZARD2_OWNED_FIELD] = True
            if preserved_manual_texts:
                labels.extend(deepcopy(preserved_manual_texts))
            app.project_controller.replace_model_collection("texts", labels, app=app, source="wizard2:texts")

            # A32: pełny stan formularza i ręcznych korekt U/V zapisujemy razem
            # z projektem. Po ponownym otwarciu nie trzeba odtwarzać go z geometrii.
            try:
                app._wizard2_edit_state = capture_wizard2_edit_state(
                    {key: var.get() for key, var in vars_.items()},
                    manual_overrides=layout_manual_overrides,
                    preview_surface=layout_preview_surface_var.get(),
                    migrated_from_legacy=False,
                )
            except Exception as _edit_state_error:
                app._wizard2_edit_state = None
                app.log_exception("open_new_case_wizard_v2/capture_edit_state", _edit_state_error)

            # A29: automatyczny self-check mostu po zapisaniu wszystkich danych
            # do modelu, ale jeszcze przed ewentualnym automatycznym zapisem pliku.
            display_actual_params = {}
            if display_bridge_expectation is not None:
                for _key in display_bridge_expectation.params:
                    try:
                        display_actual_params[_key] = app.entries[_key].get()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                _display_enabled = bool(app.lid_display_enabled_var.get())
            except Exception:
                _display_enabled = False
            bridge_report = audit_bridge(
                bridge_expectations, app.holes,
                service=wizard2_preset_service,
                display_expectation=display_bridge_expectation,
                display_actual_params=display_actual_params,
                display_enabled=_display_enabled,
            )
            app._wizard2_last_bridge_report = bridge_report.to_dict()
            # A30: tylko stan, który przeszedł self-check A29, staje się trwałą
            # migawką mostu zapisywaną razem z projektem. Migawka bazuje na
            # faktycznie utworzonych rekordach, a nie na późniejszym stanie biblioteki.
            if bridge_report.ok:
                app._wizard2_bridge_manifest = build_bridge_manifest(
                    bridge_expectations, app.holes,
                    display_expectation=display_bridge_expectation,
                    display_actual_params=display_actual_params,
                    display_enabled=_display_enabled,
                )
                if isinstance(getattr(app, "_wizard2_edit_state", None), dict):
                    app._wizard2_edit_state["bridge_baseline_sha256"] = str(
                        app._wizard2_bridge_manifest.get("baseline_sha256", "") or ""
                    )
            else:
                app._wizard2_bridge_manifest = None
            app._wizard2_last_persistent_bridge_report = None
            app.write_log(bridge_report.summary())
            for _issue in bridge_report.issues:
                app.write_log(f"Kreator 2.0 most [{_issue.code}]: {_issue.message}")

            app.refresh_holes_tree()
            if hasattr(app, "texts_tree"):
                app.refresh_texts_tree()
            if hasattr(app, "case_dimension_summary_var"):
                app.update_case_dimension_summary()
            try:
                app.file_name_entry.delete(0, "end")
                app.file_name_entry.insert(0, safe_filename(vars_["title"].get().strip() or "nowa_obudowa"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            # FIX278W1720A: po utworzeniu projektu kreator musi natychmiast
            # opublikować pełny stan do Mini 3D. Samo draw_preview() używa
            # debounce oraz synchronizacji force=False, co po masowej zmianie
            # parametrów kreatora mogło pozostawić viewer na pustym/starym
            # desktop_project.json.
            app.draw_preview(reason="wizard_project_created", immediate=True)
            try:
                app._desktop_web_viewer_signature = None
                app.sync_desktop_web_viewer(force=True)
            except Exception as sync_error:
                app.log_exception("open_new_case_wizard_v2/mini3d_force_sync", sync_error)
            try:
                viewer = getattr(app, "embedded_mini_3d_viewer", None)
                if viewer is not None and getattr(viewer, "ready", False):
                    # A50H2: NIE wysyłamy F5 do reparentowanego Edge. Reload był
                    # momentem, w którym compositor potrafił zgubić powierzchnię
                    # i zostawić czarny embedded viewport. Projekt jest już
                    # opublikowany przez sync_desktop_web_viewer(force=True),
                    # a desktop_viewer sam odbiera zmianę pliku runtime.
                    app.after(220, viewer.resize)
                    # Nowy projekt ma być pokazany jako kompletna obudowa,
                    # niezależnie od trybu zapamiętanego po poprzednim projekcie.
                    app.after(520, viewer.set_assembly_mode)
                    app.after(900, viewer.fit)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            app.select_app_tab("tab_case")
            try:
                app.set_status_message(bridge_report.summary())
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            if not bridge_report.ok:
                _details = "\n".join(issue.message for issue in bridge_report.issues[:8])
                raise RuntimeError(
                    "Kontrola mostu Kreatora 2.0 nie powiodła się. "
                    "Projekt zostanie przywrócony.\n\n"
                    + bridge_report.summary() + "\n" + _details
                )

            if save_after_create:
                try:
                    io_fs.ensure_directory(PROJECTS_DIR, parents=True, exist_ok=True)
                    if edit_mode and edit_original_path:
                        # Edycja A32 aktualizuje ten sam plik — nie tworzy kopii
                        # tylko dlatego, że nazwa projektu w formularzu się zmieniła.
                        save_path = edit_original_path
                        app.write_project_to_path(save_path, show_message=True)
                    else:
                        save_path = PROJECTS_DIR / project_file_name
                        if save_path.exists():
                            overwrite = messagebox.askyesno(
                                "Kreator 2.0 — plik istnieje",
                                "Projekt o takiej nazwie już istnieje:\n\n"
                                f"{save_path}\n\n"
                                "Nadpisać ten plik?",
                                parent=win,
                            )
                            if overwrite:
                                app.write_project_to_path(save_path, show_message=True)
                        else:
                            app.write_project_to_path(save_path, show_message=True)
                except Exception as save_error:
                    app.log_exception("open_new_case_wizard_v2/save_after_create", save_error)
                    raise

            transaction_committed = True
            app.write_log(
                f"Kreator 2.0: {'zaktualizowano' if edit_mode else 'utworzono'} projekt '{vars_['title'].get()}'; "
                f"zewn. {v['case_w']:.1f} x {v['case_l']:.1f} x {v['case_h']:.1f} mm."
            )
            on_close()
            return True
        except Exception as e:
            layout_plan_cache["apply_plan"] = None
            error_text = str(e)
            if transaction_guard is not None and not transaction_committed:
                try:
                    rollback_wizard_transaction(app, transaction_guard)
                    error_text += "\n\nStan projektu został przywrócony."
                except Exception as rollback_error:
                    app.log_exception("open_new_case_wizard_v2/rollback", rollback_error)
                    error_text += "\n\n" + str(rollback_error)
            try:
                app.log_exception("open_new_case_wizard_v2/apply", e)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            messagebox.showerror("Kreator 2.0", error_text, parent=win)

    def apply_wizard_and_build():
        """R9.12F: jednym kliknięciem utwórz projekt i uruchom eksport STL.

        Najpierw normalna ścieżka „Utwórz projekt” (walidacja, transakcja,
        Mini3D, opcjonalny zapis). Eksport startuje tylko po sukcesie, przez
        tę samą komendę co menu Eksport → Generuj STL.
        """
        if apply_wizard() is not True:
            return
        generate = getattr(app, "generate_stl_file", None)
        if not callable(generate):
            return

        def _start_export():
            try:
                generate()
            except Exception as export_error:
                try:
                    app.log_exception("open_new_case_wizard_v2/build_stl", export_error)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                messagebox.showerror("Wykonaj obudowę", str(export_error))

        # Po zamknięciu kreatora główne okno musi przetworzyć odświeżenie
        # podglądu i synchronizację Mini3D zanim ruszy eksport.
        app.after(400, _start_export)

    buttons = ttk.Frame(root)
    buttons.grid(row=2, column=0, sticky="ew", pady=(12, 0))
    ttk.Button(buttons, text="Anuluj", command=on_close).pack(side="right")
    ttk.Button(buttons, text="Wykonaj obudowę", command=apply_wizard_and_build).pack(
        side="right", padx=(0, 8)
    )
    ttk.Button(
        buttons, text=("Zastosuj zmiany" if edit_mode else "Utwórz projekt"), command=apply_wizard
    ).pack(side="right", padx=(0, 8))
    ttk.Button(buttons, text="Przelicz", command=update_summary).pack(side="left")

