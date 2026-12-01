"""FIX278W1710: uporządkowany ekran startowy kreatora.

Bazuje na wydzielonym kreatorze FIX278W1130.

Moduł zachowuje istniejący przepływ i obliczenia kreatora, ale usuwa
ponad 2000 linii odpowiedzialności UI z głównej klasy CaseLabApp.
"""

from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_app.ui_state_manager import io_adapter as _ui_io_adapter
io_fs = _ui_io_adapter()
import sys
import tkinter as tk
from tkinter import ttk, messagebox

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
PROJECTS_DIR = _domain_symbol("caselab_app.foundation", "PROJECTS_DIR")
safe_filename = _domain_symbol("caselab_app.foundation", "safe_filename")


def open_new_case_wizard(app):
    """Kreator startowy: z wymiarów płytki/elementu tworzy sensowny projekt obudowy."""
    if getattr(app, "_new_case_wizard_open", False):
        try:
            app._new_case_wizard_window.lift()
            app._new_case_wizard_window.focus_force()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return

    win = tk.Toplevel(app)
    app._new_case_wizard_open = True
    app._new_case_wizard_window = win
    win.title("Kreator nowej obudowy")
    win.geometry("1180x880")
    win.minsize(960, 740)
    win.transient(app)

    def on_close():
        app._new_case_wizard_open = False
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
        "button": tk.BooleanVar(value=False),
        "switch_rect": tk.BooleanVar(value=False),
        "oled": tk.BooleanVar(value=False),
        "vent_lid": tk.BooleanVar(value=False),
        "vent_side": tk.BooleanVar(value=False),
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
        "button_count": tk.StringVar(value="1"),
        "switch_rect_count": tk.StringVar(value="1"),
        "oled_count": tk.StringVar(value="1"),
        "vent_lid_count": tk.StringVar(value="1"),
        "vent_side_count": tk.StringVar(value="1"),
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
        "button_wall": tk.StringVar(value="lid"),
        "oled_wall": tk.StringVar(value="lid"),
        "text_label_wall": tk.StringVar(value="lid"),
        "vent_side_wall": tk.StringVar(value="left"),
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
        "button_x": tk.StringVar(value="0"),
        "button_y": tk.StringVar(value="0"),
        "oled_x": tk.StringVar(value="0"),
        "oled_y": tk.StringVar(value="0"),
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

    # FIX278W1710: ponowne otwarcie kreatora zachowuje ostatnio wpisane wartości.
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
    ttk.Label(header, text="Kreator nowej obudowy", font=("Segoe UI", 16, "bold")).grid(row=0, column=0, sticky="w")
    ttk.Label(
        header,
        text="Najpierw wybierz zastosowanie i konstrukcję. Kolejne sekcje zachowują pełne ustawienia techniczne.",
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
    body.columnconfigure(0, weight=1)
    body.columnconfigure(1, weight=1)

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
                widgets[1].configure(font=("Segoe UI", 10, "bold" if active else "normal"))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        start_description_var.set(project_descriptions.get(selected, ""))

    for col, value in enumerate(project_types):
        card = ttk.Frame(cards, padding=8, relief="groove", borderwidth=1)
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 4, 0))
        radio = ttk.Radiobutton(card, text=value, variable=vars_["project_type"], value=value, command=refresh_start_cards)
        radio.pack(anchor="w")
        short = ttk.Label(card, text=project_descriptions[value], wraplength=220, foreground="#52606D", justify="left")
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
    features.grid(row=6, column=0, columnspan=2, sticky="ew", padx=(0, 0), pady=(6, 0))
    summary = ttk.LabelFrame(body, text="4. Podsumowanie", padding=8)
    summary.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=(0, 0), pady=(4, 0))
    summary.rowconfigure(0, weight=1)
    summary.columnconfigure(0, weight=1)

    wizard_tips = {
        "construction_mode_wizard": "Wybiera konstrukcję tworzoną przez kreator. Dwie połówki poziome zapisują tryb half_lower/half_upper i automatycznie ustawiają linię podziału w połowie wysokości.",
        "project_type": "Wybiera ogólny charakter projektu. Elektronika tworzy PCB i mocowania; pudełko/organizer nie wymuszają płytki ani słupków PCB.",
        "template": "Szybki zestaw startowy. Po wyborze szablonu kreator ustawia typowe wymiary i elementy, ale możesz je potem ręcznie zmienić.",
        "title": "Nazwa projektu. Trafi też jako propozycja nazwy pliku i, jeśli zaznaczysz napis, na pokrywkę.",
        "closure": "Sposób zamknięcia pokrywki. Opcja 'Pokrywka rant' ustawia rant wewnętrzny pokrywki z domyślną grubością 2.0 mm. Śruby tworzą słupki i otwory montażowe; zatrzaski tworzą zaczepy; bez śrub daje prostszą pokrywkę.",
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
        "material": "Materiał druku. Kreator dobiera z tego orientacyjny luz: PLA mniejszy, PETG średni, ABS/ASA większy.",
        "usb_c": "Dodaje zaokrąglony otwór USB-C. Ścianę wybierasz niżej w sekcji pozycji elementów startowych.",
        "micro_usb": "Dodaje mniejszy otwór serwisowy Micro USB. Ścianę wybierasz niżej.",
        "power": "Dodaje okrągły otwór zasilania DC. Ścianę wybierasz niżej.",
        "ethernet": "Dodaje większy otwór RJ45/Ethernet. Ścianę wybierasz niżej.",
        "db9": "Dodaje komplet DB9 PCB wg rysunku: otwór D-sub 17.8 x 9.2 mm oraz dwa otwory śrub Ø3.2 z rozstawem 25 mm. Ścianę wybierasz niżej.",
        "cable": "Dodaje przepust przewodu. Ścianę wybierasz niżej.",
        "led": "Dodaje otwór LED. Domyślnie LID, ale możesz wybrać inną ścianę.",
        "button": "Dodaje okrągły otwór przycisku. Domyślnie LID, ale możesz wybrać inną ścianę.",
        "switch_rect": "Dodaje prostokątny/zaokrąglony otwór przełącznika. Ścianę wybierasz niżej.",
        "oled": "Dodaje okno OLED/TFT. Domyślnie LID; jeśli wybierzesz inną ścianę, kreator doda zwykły otwór okna na tej ścianie.",
        "vent_lid": "Dodaje rząd szczelin wentylacyjnych w pokrywce.",
        "vent_side": "Dodaje szczeliny wentylacyjne na wybranej ścianie bocznej lub pionowej.",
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
        label_widget = ttk.Label(parent, text=label)
        label_widget.grid(row=row, column=0, sticky="w", pady=3)
        attach_wizard_tip(label_widget, key)
        cb = ttk.Combobox(parent, textvariable=vars_[key], values=values, state="readonly", width=24)
        cb.grid(row=row, column=1, sticky="ew", padx=(8, 0), pady=3)
        attach_wizard_tip(cb, key)
        return cb

    def add_entry(parent, row, label, key, unit="mm"):
        param_key = str(key or "")
        if param_key.endswith("_wizard"):
            param_key = param_key[:-7]
        unit = app.get_param_unit_label(param_key, unit)
        label_widget = ttk.Label(parent, text=label)
        label_widget.grid(row=row, column=0, sticky="w", pady=3)
        attach_wizard_tip(label_widget, key)
        box = ttk.Frame(parent)
        box.grid(row=row, column=1, sticky="ew", padx=(8, 0), pady=3)
        e = ttk.Entry(box, textvariable=vars_[key], width=9, justify="right")
        e.pack(side="left")
        attach_wizard_tip(e, key)
        ttk.Label(box, text=unit, width=3, foreground="#666666").pack(side="left", padx=(5, 0))
        return e

    def add_check(parent, row, label, key):
        cb = ttk.Checkbutton(parent, text=label, variable=vars_[key])
        cb.grid(row=row, column=0, columnspan=2, sticky="w", pady=3)
        attach_wizard_tip(cb, key)
        return cb

    for frame in (left, right):
        frame.columnconfigure(1, weight=1)

    ttk.Label(left, text="Ustawienia techniczne wybranego wariantu", font=("Segoe UI", 10, "bold")).grid(
        row=0, column=0, columnspan=2, sticky="w", pady=(0, 5)
    )
    add_combo(
        left,
        1,
        "Pokrywka / zamykanie",
        "closure",
        ["Śruby M3", "Śruby M2.5", "Pokrywka rant", "Zatrzaski", "Na wcisk od góry", "Nasadzana na górną krawędź", "Bez śrub"],
    )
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
    add_check(right, 52, "Auto offset PCB ze złączy", "connector_offset_auto")
    add_entry(right, 53, "DB9/front wystaje poza PCB", "front_connector_overhang")
    add_entry(right, 49, "USB/back wystaje poza PCB", "back_connector_overhang")
    add_entry(right, 50, "Luz DB9 do FRONT", "front_connector_target_gap")
    add_entry(right, 51, "Luz USB do BACK", "back_connector_target_gap")
    add_entry(right, 52, "PCB Y offset", "pcb_y_offset")
    add_check(right, 53, "Cienki panel BACK przy PCB", "thin_back_panel")
    add_entry(right, 49, "Grubość cienkiego panelu", "thin_back_panel_th")
    add_check(right, 50, "FRONT blisko PCB / wolny środek", "front_panel_near_pcb")
    add_entry(right, 51, "Wolny środek FRONT W", "front_panel_center_relief_w")
    add_check(right, 52, "BACK blisko PCB / wolny środek", "back_panel_near_pcb")
    add_entry(right, 53, "Wolny środek BACK W", "back_panel_center_relief_w")
    add_entry(right, 49, "Luz montażowy panelu", "panel_clearance_wizard")
    add_entry(right, 50, "Wypustki liczba 0/2/4", "panel_press_tab_count_wizard")
    add_entry(right, 51, "Wypustka W", "panel_press_tab_w_wizard")
    add_entry(right, 52, "Wypustka H", "panel_press_tab_h_wizard")
    add_entry(right, 53, "Wypustka głębokość", "panel_press_tab_depth_wizard")
    add_entry(right, 49, "Luz gniazda wypustki panelu", "panel_press_tab_clearance_wizard")
    add_entry(right, 50, "Ścianka wspólna", "wall")
    add_check(right, 51, "Osobne ścianki FRONT/BACK/LEFT/RIGHT", "wall_individual")
    add_entry(right, 52, "Ścianka FRONT", "wall_front_wizard")
    add_entry(right, 53, "Ścianka BACK", "wall_back_wizard")
    add_entry(right, 49, "Ścianka LEFT", "wall_left_wizard")
    add_entry(right, 50, "Ścianka RIGHT", "wall_right_wizard")
    add_entry(right, 51, "Promień narożników", "corner_r")
    add_entry(right, 52, "Wysokość słupków PCB", "post_h")
    add_entry(right, 53, "Średnica słupków PCB", "post_d")
    add_entry(right, 49, "Odsunięcie słupków", "post_offset")
    add_entry(right, 50, "Wsunięcie rantu pokrywki", "lid_rim_inset_wizard")
    add_combo(right, 51, "Materiał", "material", ["PLA", "PETG", "ABS/ASA"])
    add_check(right, 52, "Auto słupki z otworem pod PCB", "hole_posts_auto")
    add_entry(right, 53, "Margines słupków od krawędzi PCB", "pcb_post_edge_margin")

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
        ("button", "Przycisk 6 mm na pokrywce"),
        ("switch_rect", "Przełącznik prostokątny"),
        ("oled", "Okno OLED/TFT w pokrywce"),
        ("vent_lid", "Wentylacja w pokrywce"),
        ("vent_side", "Wentylacja boczna"),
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

    # FIX250E: parametry położenia elementów startowych.
    # Pola są widoczne od razu, ale używane tylko dla zaznaczonych elementów.
    placement = ttk.LabelFrame(features, text="Pozycje elementów startowych", padding=6)
    placement.grid(row=(len(feature_items) + 1) // 2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
    for c in range(6):
        placement.columnconfigure(c, weight=1 if c in (1, 3, 5) else 0)

    # FIX250I: elementy startowe mogą być dodawane nie tylko na ściany obudowy,
    # ale również bezpośrednio na panele wsuwane / wyjmowane.
    wall_values = ["front", "back", "left", "right", "lid", "bottom", "panel_front", "panel_back"]

    def add_pos_pair(row, col, label, wall_key, key_a, key_b, tip_key, label_a="X", label_b="Z/Y"):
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

    vent_wall_row = ttk.Frame(placement)
    vent_wall_row.grid(row=3, column=2, columnspan=2, sticky="ew", pady=2)
    ttk.Label(vent_wall_row, text="Went. boczna").pack(side="left")
    vent_wall_cb = ttk.Combobox(vent_wall_row, textvariable=vars_["vent_side_wall"], values=["front", "back", "left", "right"], state="readonly", width=7)
    vent_wall_cb.pack(side="left", padx=(6, 0))
    attach_wizard_tip(vent_wall_cb, "vent_side")

    text_row = ttk.Frame(placement)
    text_row.grid(row=4, column=0, columnspan=6, sticky="ew", pady=(4, 0))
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

    # FIX252D: parametry paneli FRONT/BACK przeniesiono wyżej,
    # bezpośrednio pod wybór trybu paneli. W tej dolnej sekcji zostają
    # tylko pozycje elementów startowych i napis.

    summary_text = tk.Text(summary, height=14, wrap="word", relief="flat", background="#f8fafc")
    summary_text.grid(row=0, column=0, sticky="nsew")

    def parse_mm(key, default):
        try:
            return float(str(vars_[key].get()).replace(",", "."))
        except Exception:
            return float(default)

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
        """Zwraca kolejne pozycje dla wielu sztuk elementu startowego.

        Duplikaty są rozsuwane po osi X wokół pozycji bazowej, żeby domyślne
        ustawienie nadal było środkiem ściany/panelu/pokrywki.
        """
        total = start_count(feature_key)
        wall = wall_value(wall_key)
        base_x, base_y, base_z = wall_coords(wall, a_key, b_key, default_b)
        for idx, dx in enumerate(spread_offsets(total, spacing)):
            yield idx, total, wall, base_x + dx, base_y, base_z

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
        """Zwraca współrzędne dla otworu/napisu z kreatora.

        Dla ścian pionowych oraz panel_front/panel_back druga współrzędna jest wysokością Z.
        Dla LID/BOTTOM ta sama kontrolka działa jako Y, a Z zostaje 0.
        """
        a = parse_pos_mm(pos_a, 0)
        b = parse_pos_mm(pos_b, default_b)
        if wall in ("lid", "lid_inside", "bottom", "bottom_inside"):
            return a, b, 0
        return a, 0, b

    def wall_pos_text(wall_key, a_key, b_key):
        w = wall_value(wall_key)
        axis = "Y" if w in ("lid", "lid_inside", "bottom", "bottom_inside") else "Z"
        return f"{w.upper()} X={vars_[a_key].get()} {axis}={vars_[b_key].get()}"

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
            try:
                vars_["pcb_under_h"].set(f"{under_h:.1f}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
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
            try:
                vars_["pcb_y_offset"].set(f"{pcb_y_offset:.1f}")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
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
        front_recessed_panel = bool(vars_.get("front_panel", tk.BooleanVar(value=False)).get()) and vars_["front_panel_mount"].get() == "wpuszczany od przodu"
        back_recessed_panel = bool(vars_.get("back_panel", tk.BooleanVar(value=False)).get()) and vars_["back_panel_mount"].get() == "wpuszczany od przodu"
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
        needed_inner_w = board_w + 2 * side
        case_w = needed_inner_w + wall_left + wall_right
        if connector_auto:
            case_l = board_l + front_overhang + back_overhang + front_target_gap + back_target_gap + wall_front + wall_back
        else:
            case_l = board_l + 2 * side + wall_front + wall_back
        # FIX256A: jeśli LiPo/elementy pod PCB zwiększają prześwit pod płytką,
        # powiększamy wysokość body, żeby nie zabierać miejsca elementom na PCB.
        case_h = board_h + board_th + under_h + bottom + top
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
        }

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
        ]
        errors = []
        for key, label, min_v, max_v in checks:
            raw = str(vars_[key].get()).strip().replace(",", ".")
            try:
                value = float(raw)
            except Exception:
                errors.append(f"{label}: wpisz liczbę w mm.")
                continue
            if value < min_v or value > max_v:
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
                if value < 0 or value > 500:
                    errors.append(f"{label}: {value:g} mm poza zakresem 0–500 mm.")
            except Exception:
                errors.append(f"{label}: wpisz liczbę w mm albo 'auto'.")

        v = computed_values()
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
        if errors:
            messagebox.showwarning("Kreator obudowy — sprawdź dane", "Popraw wartości:\n\n" + "\n".join(errors), parent=win)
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
            "micro_usb", "ethernet", "db9", "cable", "switch_rect", "vent_lid", "vent_side",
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
        lines = [
            f"Projekt: {vars_['title'].get()}",
            f"Typ: {vars_['project_type'].get()}",
            f"Konstrukcja: {vars_['construction_mode_wizard'].get()}",
            f"Zewnętrzne: X={v['case_w']:.1f}  Y={v['case_l']:.1f}  Z={v['case_h']:.1f} mm",
            f"PCB: {v['board_w']:.1f} x {v['board_l']:.1f} x {v['board_th']:.1f} mm | podstawa/bottom {v['bottom']:.1f} mm",
            f"Wewnętrzne ok.: X={v['board_w'] + 2*v['side']:.1f}  Y={v['board_l'] + 2*v['side']:.1f} mm",
            (f"Ścianki: FRONT={v['wall_front']:.1f} BACK={v['wall_back']:.1f} LEFT={v['wall_left']:.1f} RIGHT={v['wall_right']:.1f} mm | luz druku: {v['clearance']:.2f} mm" if (bool(vars_.get('wall_individual', tk.BooleanVar(value=False)).get()) or v.get("front_recessed_panel") or v.get("back_recessed_panel")) else f"Ścianki: wspólna {v['wall_common']:.1f} mm | luz druku: {v['clearance']:.2f} mm"),
            f"Pokrywka: {vars_['closure'].get()}",
            (f"Rant pokrywki: 2.0 mm | wsunięcie: {parse_mm('lid_rim_inset_wizard', 1.0):.1f} mm" if vars_["closure"].get() == "Pokrywka rant" else f"Rant pokrywki: {1.8 if vars_['closure'].get() == 'Nasadzana na górną krawędź' else 1.6:.1f} mm | wsunięcie: {parse_mm('lid_rim_inset_wizard', 1.0):.1f} mm"),
            f"PCB: {vars_['pcb_mount'].get()} | słupki {parse_mm('post_h', 10):.1f} x Ø{parse_mm('post_d', 7):.1f} mm | offset {parse_mm('post_offset', 8):.1f} mm",
            ((f"Wsuwanie PCB: FRONT → BACK; szczeliny BACK otwarte do FRONT; pod PCB {parse_mm('pcb_under_h', 4):.1f} mm; PCB Y offset={computed_values().get('pcb_y_offset', 0):.1f} mm; głębokość szczeliny auto od średnicy słupka; auto={'ON' if vars_['slide_posts_auto'].get() else 'OFF'}") if vars_["pcb_mount"].get() == "Wsuwana płytka w słupki" else (f"Słupki z otworem: auto pod PCB={'ON' if vars_['hole_posts_auto'].get() else 'OFF'}, margines od krawędzi PCB={parse_mm('pcb_post_edge_margin', 5):.1f} mm" if vars_["pcb_mount"].get() in ["Słupki z otworami", "Słupki z otworem + tylna podpora", "Słupki z otworem + tylne zatrzaski"] else "Wsuwanie PCB: nie dotyczy")),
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
            ("button", "przycisk", lambda: wall_pos_text("button_wall", "button_x", "button_y")),
            ("switch_rect", "przełącznik", lambda: wall_pos_text("switch_wall", "switch_x", "switch_z")),
            ("oled", "okno OLED/TFT", lambda: wall_pos_text("oled_wall", "oled_x", "oled_y")),
            ("vent_lid", "wentylacja pokrywki", lambda: "automatycznie, środek LID"),
            ("vent_side", "wentylacja boczna", lambda: f"automatycznie, {wall_value('vent_side_wall').upper()}"),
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
                lines.append(f"- {label}{qty_txt} ({pos_fn()})")
        if not any_feature:
            lines.append("- brak — elementy startowe są domyślnie wyłączone")
        if warnings:
            lines += ["", "Kontrola:"] + [f"- {w}" for w in warnings]
        summary_text.configure(state="normal")
        summary_text.delete("1.0", "end")
        summary_text.insert("end", "\n".join(lines))
        summary_text.configure(state="disabled")

    for var in vars_.values():
        try:
            var.trace_add("write", update_summary)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    for key in ["pcb_mount", "slide_posts_auto", "hole_posts_auto", "pcb_post_edge_margin", "board_w", "board_l", "board_th", "pcb_under_h", "side_margin", "wall", "wall_individual", "wall_front_wizard", "wall_back_wizard", "wall_left_wizard", "wall_right_wizard", "post_d", "material", "panel_clearance_wizard", "panel_press_tab_count_wizard", "panel_press_tab_w_wizard", "panel_press_tab_h_wizard", "panel_press_tab_depth_wizard", "panel_press_tab_clearance_wizard", "battery_lipo_enabled_wizard", "battery_lipo_w_wizard", "battery_lipo_l_wizard", "battery_lipo_h_wizard", "battery_lipo_clearance_wizard", "battery_lipo_x_wizard", "battery_lipo_y_wizard", "battery_lipo_auto_raise_pcb_wizard", "battery_lipo_tray_enabled_wizard", "battery_lipo_tray_wall_wizard", "battery_lipo_tray_h_wizard", "battery_lipo_tray_gap_wizard", "battery_lipo_tray_end_stops_wizard", "battery_lipo_wire_channel_wizard", "battery_lipo_wire_channel_side_wizard", "battery_lipo_wire_channel_w_wizard", "battery_lipo_pocket_enabled_wizard", "battery_lipo_pocket_wall_wizard", "battery_lipo_pocket_h_wizard", "battery_lipo_pocket_gap_wizard", "battery_lipo_pocket_wire_holes_wizard", "battery_lipo_pocket_wire_hole_side_wizard", "battery_lipo_pocket_wire_hole_d_wizard", "battery_lipo_pocket_wire_hole_spacing_wizard", "battery_lipo_hatch_enabled_wizard", "battery_lipo_hatch_screw_enabled_wizard", "front_panel_near_pcb", "back_panel_near_pcb", "front_panel_center_relief_w", "back_panel_center_relief_w", "pcb_y_offset", "connector_offset_auto", "front_connector_overhang", "back_connector_overhang", "front_connector_target_gap", "back_connector_target_gap",
                "usb_c_count", "micro_usb_count", "power_count", "ethernet_count", "db9_count", "cable_count", "led_count", "button_count", "switch_rect_count", "oled_count", "vent_lid_count", "vent_side_count", "sensor_holes_count", "mounting_holes_count", "text_label_count"]:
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
        try:
            v = validate_wizard_values()
            if v is None:
                return

            project_title = vars_["title"].get().strip() or "Nowa obudowa"
            project_file_name = safe_filename(project_title) + ".caselab.json"
            confirm_text = (
                "Czy ustawienia kreatora są OK i utworzyć projekt?\n\n"
                f"Nazwa projektu: {project_title}\n"
                f"Plik projektu: {project_file_name}\n"
                f"Typ: {vars_['project_type'].get()}\n"
                f"Konstrukcja: {vars_['construction_mode_wizard'].get()}\n"
                f"Obudowa: X={v['case_w']:.1f}  Y={v['case_l']:.1f}  Z={v['case_h']:.1f} mm\n"
                f"Pokrywka/zamykanie: {vars_['closure'].get()}\n"
                f"Mocowanie PCB: {vars_['pcb_mount'].get()}\n"
                f"LiPo pod PCB: {'ON' if bool(vars_['battery_lipo_enabled_wizard'].get()) else 'OFF'}\n"
f"Panele wciskane: {'ON' if (parse_mm('panel_press_tab_count_wizard', 4) > 0) else 'OFF'}\n\n"
                "Niezapisane zmiany w aktualnym projekcie zostaną zastąpione."
            )
            if not messagebox.askyesno("Kreator obudowy — potwierdzenie", confirm_text, parent=win):
                return

            # FIX251H: przed zastąpieniem bieżącego projektu kreatorem
            # zapisujemy aktualny stan do kopii zapasowej.
            app.make_current_project_state_backup(reason="before_wizard")

            save_after_create = messagebox.askyesno(
                "Kreator obudowy — zapis",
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

            app._set_defaults()
            # R4.3: kreator buduje nowy model na lokalnym draftcie. Publikacja
            # kolekcji do ProjectState następuje atomowo przez ProjectController.
            wizard_holes = []
            app.editing_hole_index = None
            app._active_hole_identity = None
            app.editing_text_index = None
            app.set_current_project_path(None)
            app._last_saved_project_hash = None
            app.set_project_title(vars_["title"].get().strip() or "Nowa obudowa")

            round_case = "Okrągła" in vars_["project_type"].get()
            if hasattr(app, "case_shape"):
                app.case_shape.set("okrągła" if round_case else "prostokątna")
            if hasattr(app, "shell_construction_mode"):
                app.shell_construction_mode.set(vars_["construction_mode_wizard"].get())
                app.on_shell_construction_mode_changed()
            # Dla nowej konstrukcji kreator ustawia bezpieczny podział 50/50.
            if app.is_two_halves_mode(vars_["construction_mode_wizard"].get()):
                app.set_entry_value("shell_split_z", max(v["case_h"] / 2.0, 3.0))
                app.set_entry_value("shell_upper_h", max(v["case_h"] - max(v["case_h"] / 2.0, 3.0), 0.01))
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
                        wizard_holes.append(make_hole(count_suffix("USB-C", idx, total), w, "rounded", x, y, z, 12, 6, 1.2))
                if vars_["micro_usb"].get():
                    for idx, total, w, x, y, z in wizard_instances("micro_usb", "micro_usb_wall", "micro_usb_x", "micro_usb_z", z_mid, 14):
                        wizard_holes.append(make_hole(count_suffix("Micro USB", idx, total), w, "micro_usb", x, y, z, 8, 4, 1.0))
                if vars_["power"].get():
                    for idx, total, w, x, y, z in wizard_instances("power", "power_wall", "power_x", "power_z", z_mid, 16):
                        wizard_holes.append(make_hole(count_suffix("Zasilanie DC", idx, total), w, "circle", x, y, z, 8, 8, 0))
                if vars_["ethernet"].get():
                    for idx, total, w, x, y, z in wizard_instances("ethernet", "ethernet_wall", "ethernet_x", "ethernet_z", z_mid + 1, 24):
                        wizard_holes.append(make_hole(count_suffix("RJ45", idx, total), w, "rj45", x, y, z, 16, 14, 1.2))
                if vars_["db9"].get():
                    for idx, total, w, db9_x, db9_y, db9_z in wizard_instances("db9", "db9_wall", "db9_x", "db9_z", z_mid, 48):
                        suffix = "" if total <= 1 else f" {idx + 1}"
                        # FIX252Y: domyślny kreator używa wymiarów z rysunku złącza PCB:
                        # obrys kołnierza 30.9 x 12.5, otwór D-sub 17.8 x 9.2,
                        # śruby 2x Ø3.2 w rozstawie 25 mm. Całość jest jedną grupą logiczną.
                        group_id = app.make_compound_group_id("db9")
                        main_h = make_hole(f"DB9{suffix}", w, "db9_module", db9_x, db9_y, db9_z, 17.8, 9.2, 0)
                        main_h.update({"group_id": group_id, "group_name": f"DB9 PCB{suffix}", "group_role": "main", "datasheet_w": 30.9, "datasheet_h": 12.5, "screw_spacing": 25.0})
                        left_h = make_hole(f"DB9 śruba L{suffix}", w, "circle", db9_x - 12.5, db9_y, db9_z, 3.2, 3.2, 0)
                        left_h.update({"group_id": group_id, "group_name": f"DB9 PCB{suffix}", "group_role": "left_screw", "screw_spacing": 25.0})
                        right_h = make_hole(f"DB9 śruba P{suffix}", w, "circle", db9_x + 12.5, db9_y, db9_z, 3.2, 3.2, 0)
                        right_h.update({"group_id": group_id, "group_name": f"DB9 PCB{suffix}", "group_role": "right_screw", "screw_spacing": 25.0})
                        wizard_holes.extend([main_h, left_h, right_h])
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
                    app.set_entry_value("front_slide_pocket_z", front_panel_z)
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
                    app.set_entry_value("back_slide_pocket_z", back_panel_z)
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
                    for set_idx, set_dx in enumerate(spread_offsets(start_count("vent_side"), 36)):
                        set_suffix = "" if start_count("vent_side") <= 1 else f" zestaw {set_idx + 1}"
                        for i, x in enumerate([-18, -9, 0, 9, 18]):
                            wizard_holes.append(make_hole(f"Wentylacja {vent_wall} {i + 1}{set_suffix}", vent_wall, "rounded", x + set_dx, 0, z_mid, 12, 2.2, 1.0))
            if vars_["led"].get():
                for idx, total, w, x, y, z in wizard_instances("led", "led_wall", "led_x", "led_y", 0, 10):
                    wizard_holes.append(make_hole(count_suffix("LED 5 mm", idx, total), w, "circle", x, y, z, 5.2, 5.2, 0))
            if vars_["button"].get():
                for idx, total, w, x, y, z in wizard_instances("button", "button_wall", "button_x", "button_y", 0, 14):
                    wizard_holes.append(make_hole(count_suffix("Przycisk 6 mm", idx, total), w, "circle", x, y, z, 6.2, 6.2, 0))
            if vars_["vent_lid"].get():
                for set_idx, set_dx in enumerate(spread_offsets(start_count("vent_lid"), 36)):
                    set_suffix = "" if start_count("vent_lid") <= 1 else f" zestaw {set_idx + 1}"
                    for i, y in enumerate([-16, -8, 0, 8, 16]):
                        wizard_holes.append(make_hole(f"Wentylacja pokrywa {i + 1}{set_suffix}", "lid", "rounded", set_dx, y, 0, 30, 2.4, 1.0))
            if vars_["sensor_holes"].get():
                for set_idx, set_dx in enumerate(spread_offsets(start_count("sensor_holes"), 32)):
                    set_suffix = "" if start_count("sensor_holes") <= 1 else f" zestaw {set_idx + 1}"
                    for i, x in enumerate([-10, 0, 10]):
                        wizard_holes.append(make_hole(f"Otwór czujnika {i + 1}{set_suffix}", "lid", "circle", x + set_dx, 18, 0, 4, 4, 0))
            if vars_["mounting_holes"].get():
                mx = max(v["case_w"] / 2 - 12, 8)
                my = max(v["case_l"] / 2 - 12, 8)
                for set_idx, set_dx in enumerate(spread_offsets(start_count("mounting_holes"), 8)):
                    set_suffix = "" if start_count("mounting_holes") <= 1 else f" zestaw {set_idx + 1}"
                    for name, x, y in [("Montaż FL", -mx, -my), ("Montaż FR", mx, -my), ("Montaż BL", -mx, my), ("Montaż BR", mx, my)]:
                        wizard_holes.append(make_hole(f"{name}{set_suffix}", "bottom", "circle", x + set_dx, y, 0, 4.2, 4.2, 0))
            if vars_["oled"].get():
                oled_wall = wall_value("oled_wall", "lid")
                if oled_wall == "lid" and start_count("oled") == 1:
                    if hasattr(app, "lid_display_enabled_var"):
                        app.lid_display_enabled_var.set(1)
                    app.set_entry_value("lid_display_window_w", 28)
                    app.set_entry_value("lid_display_window_h", 15)
                    app.set_entry_value("lid_display_pocket_w", 36)
                    app.set_entry_value("lid_display_pocket_h", 24)
                    app.set_entry_value("lid_display_x", parse_pos_mm("oled_x", 0))
                    app.set_entry_value("lid_display_y", parse_pos_mm("oled_y", 0))
                else:
                    # Przy wielu OLED lub ścianie innej niż LID dodajemy zwykłe okna jako otwory.
                    for idx, total, w, x, y, z in wizard_instances("oled", "oled_wall", "oled_x", "oled_y", z_mid, 38):
                        wizard_holes.append(make_hole(count_suffix("Okno OLED/TFT", idx, total), w, "rounded", x, y, z, 28, 15, 1.2))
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
            app.project_controller.replace_model_collection(
                "holes", wizard_holes, app=app, source="wizard:new_case:holes"
            )
            app.project_controller.replace_model_collection(
                "texts", labels, app=app, source="wizard:new_case:texts"
            )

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
                app.log_exception("open_new_case_wizard/mini3d_force_sync", sync_error)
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

            if save_after_create:
                try:
                    io_fs.ensure_directory(PROJECTS_DIR, parents=True, exist_ok=True)
                    save_path = PROJECTS_DIR / project_file_name
                    if save_path.exists():
                        overwrite = messagebox.askyesno(
                            "Kreator obudowy — plik istnieje",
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
                    app.log_exception("open_new_case_wizard/save_after_create", save_error)
                    messagebox.showerror("Kreator obudowy — zapis", str(save_error), parent=win)

            app.write_log(
                f"Kreator: utworzono projekt '{vars_['title'].get()}'; "
                f"zewn. {v['case_w']:.1f} x {v['case_l']:.1f} x {v['case_h']:.1f} mm."
            )
            on_close()
        except Exception as e:
            app.log_exception("open_new_case_wizard/apply", e)
            messagebox.showerror("Kreator obudowy", str(e), parent=win)

    buttons = ttk.Frame(root)
    buttons.grid(row=2, column=0, sticky="ew", pady=(12, 0))
    ttk.Button(buttons, text="Anuluj", command=on_close).pack(side="right")
    ttk.Button(buttons, text="Utwórz projekt", command=apply_wizard).pack(side="right", padx=(0, 8))
    ttk.Button(buttons, text="Przelicz", command=update_summary).pack(side="left")

