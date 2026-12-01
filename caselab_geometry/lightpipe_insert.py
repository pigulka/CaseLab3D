"""Parametryczna wkładka świetlna / light-pipe do otworu w obudowie.

W1746B3P: preset złożony przechowuje wspólne parametry dwóch osobnych części:
LIGHTPIPE_CLEAR drukowanego z transparentnego filamentu oraz LED_HOLDER_BLACK
drukowanego z czarnego filamentu. Holder po stronie INSIDE pozycjonuje wkładkę,
ekranuje światło na boki i utrzymuje LED bez przecinania toru optycznego.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from caselab_geometry.round_switch_fit import support_thickness_for_wall

LIGHTPIPE_KIND = "rounded_rect_lightpipe"

DEFAULT_LIGHTPIPE_PARAMS = {
    "kind": LIGHTPIPE_KIND,
    "insert_w": 8.0,
    "insert_h": 3.0,
    "corner_r": 1.0,
    "clearance": 0.15,
    "outside_projection": 0.30,
    "flange_margin": 0.80,
    "flange_th": 1.00,
    # W1746B3K: optyka LED. "none" zachowuje starą wkładkę bez gniazda.
    "led_position": "none",     # none / bottom_center / left / right / both_sides
    "led_type": "3mm",          # 3mm / 5mm / smd / custom
    "led_custom_shape": "round",# round / rect (używane dla custom)
    "led_size_x": 3.0,
    "led_size_y": 3.0,
    "led_clearance": 0.15,
    "led_pocket_depth": 0.70,
    # W1746B3P: krótki transparentny język; gniazdo LED jest w osobnym holderze.
    "side_coupler_len": 2.0,
    "side_coupler_wall": 0.60,  # legacy B3K
    "optical_tongue_th": 2.40,
    "holder_enabled": True,
    "holder_fit_clearance": 0.10,
    "holder_wall": 0.80,
    "holder_base_th": 1.00,
    "holder_rim_h": 0.80,
    "holder_full_bottom": True,
    "holder_air_gap": 0.40,
    # Cztery lokalne zaczepy w ramce holdera: łatwy montaż przy dodatnim luzie,
    # ale pewne trzymanie bez kleju.
    "holder_lock_enabled": True,
    "holder_lock_size": 0.18,
    "holder_lock_len": 1.60,
    "holder_lock_h": 0.40,
    # Pola historyczne B3H/B3J; normalize() migruje je do nowego modelu.
    "led_hole_d": 0.0,
    "led_hole_depth": 0.0,
}

LED_POSITION_ALIASES = {
    "none": "none", "brak": "none", "off": "none",
    "bottom": "bottom_center", "bottom_center": "bottom_center", "center": "bottom_center",
    "środek od spodu": "bottom_center", "srodek od spodu": "bottom_center",
    "left": "left", "lewa": "left", "lewo": "left",
    "right": "right", "prawa": "right", "prawo": "right",
    "both": "both_sides", "both_sides": "both_sides", "dwa boki": "both_sides", "oba boki": "both_sides",
}
LED_TYPE_ALIASES = {
    "3mm": "3mm", "3 mm": "3mm",
    "5mm": "5mm", "5 mm": "5mm",
    "smd": "smd",
    "custom": "custom", "własny": "custom", "wlasny": "custom",
}


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _norm_choice(value: Any, aliases: Mapping[str, str], default: str) -> str:
    key = str(value or "").strip().lower()
    return aliases.get(key, default)


def normalize_lightpipe_params(params: Mapping[str, Any] | None) -> dict[str, float | str]:
    incoming = dict(params) if isinstance(params, Mapping) else {}
    src = dict(DEFAULT_LIGHTPIPE_PARAMS)
    src.update(incoming)
    w = max(0.6, _f(src.get("insert_w"), 8.0))
    h = max(0.6, _f(src.get("insert_h"), 3.0))
    r = max(0.0, min(_f(src.get("corner_r"), 1.0), min(w, h) / 2.0 - 1e-6))
    clearance = max(0.0, _f(src.get("clearance"), 0.15))
    projection = max(0.0, _f(src.get("outside_projection"), 0.30))
    flange_margin = max(0.2, _f(src.get("flange_margin"), 0.80))
    flange_th = max(0.2, _f(src.get("flange_th"), 1.00))

    # Migracja B3H/B3J: stara cylindryczna kieszeń od spodu pozostaje identyczna.
    legacy_led_d = max(0.0, _f(incoming.get("led_hole_d"), 0.0))
    legacy_led_depth = max(0.0, _f(incoming.get("led_hole_depth"), 0.0))
    legacy_only = "led_position" not in incoming and legacy_led_d > 0.0
    if legacy_only:
        led_position = "bottom_center"
        led_type = "custom"
        led_shape = "round"
        led_size_x = legacy_led_d
        led_size_y = legacy_led_d
        led_clearance = 0.0
        led_depth = legacy_led_depth
    else:
        led_position = _norm_choice(src.get("led_position"), LED_POSITION_ALIASES, "none")
        led_type = _norm_choice(src.get("led_type"), LED_TYPE_ALIASES, "3mm")
        led_shape = str(src.get("led_custom_shape") or "round").strip().lower()
        led_shape = "rect" if led_shape in {"rect", "rectangle", "prostokąt", "prostokat"} else "round"
        led_size_x = max(0.4, _f(src.get("led_size_x"), 3.0))
        led_size_y = max(0.4, _f(src.get("led_size_y"), led_size_x))
        if led_type == "3mm":
            led_size_x = led_size_y = 3.0
            led_shape = "round"
        elif led_type == "5mm":
            led_size_x = led_size_y = 5.0
            led_shape = "round"
        elif led_type == "smd":
            if "led_size_x" not in incoming:
                led_size_x = 3.5
            if "led_size_y" not in incoming:
                led_size_y = 2.8
            led_shape = "rect"
        led_clearance = max(0.0, _f(src.get("led_clearance"), 0.15))
        led_depth = max(0.0, _f(src.get("led_pocket_depth"), 0.70))

    side_len = max(0.8, _f(src.get("side_coupler_len"), 2.0))
    side_wall = max(0.3, _f(src.get("side_coupler_wall"), 0.60))
    optical_tongue_th = max(0.6, _f(src.get("optical_tongue_th"), 2.40))
    holder_enabled_raw = src.get("holder_enabled", True)
    if isinstance(holder_enabled_raw, str):
        holder_enabled = holder_enabled_raw.strip().lower() not in {"0", "false", "nie", "no", "off", ""}
    else:
        holder_enabled = bool(holder_enabled_raw)
    holder_fit_clearance = max(-0.15, min(1.0, _f(src.get("holder_fit_clearance"), 0.10)))
    holder_wall = max(0.45, _f(src.get("holder_wall"), 0.80))
    holder_base_th = max(0.5, _f(src.get("holder_base_th"), 1.00))
    holder_rim_h = max(0.3, _f(src.get("holder_rim_h"), 0.80))
    holder_full_bottom_raw = src.get("holder_full_bottom", True)
    if isinstance(holder_full_bottom_raw, str):
        holder_full_bottom = holder_full_bottom_raw.strip().lower() not in {"0", "false", "nie", "no", "off", ""}
    else:
        holder_full_bottom = bool(holder_full_bottom_raw)
    holder_air_gap = max(0.0, _f(src.get("holder_air_gap"), 0.40))
    holder_lock_raw = src.get("holder_lock_enabled", True)
    if isinstance(holder_lock_raw, str):
        holder_lock_enabled = holder_lock_raw.strip().lower() not in {"0", "false", "nie", "no", "off", ""}
    else:
        holder_lock_enabled = bool(holder_lock_raw)
    holder_lock_size = max(0.0, min(0.6, _f(src.get("holder_lock_size"), 0.18)))
    holder_lock_len = max(0.4, _f(src.get("holder_lock_len"), 1.60))
    holder_lock_h = max(0.2, min(holder_rim_h, _f(src.get("holder_lock_h"), 0.40)))
    pocket_w = led_size_x + 2.0 * led_clearance
    pocket_h = led_size_y + 2.0 * led_clearance

    legacy_out_d = pocket_w if led_position == "bottom_center" and led_shape == "round" else 0.0
    legacy_out_depth = led_depth if led_position == "bottom_center" else 0.0
    return {
        "kind": LIGHTPIPE_KIND,
        "insert_w": w,
        "insert_h": h,
        "corner_r": r,
        "clearance": clearance,
        "outside_projection": projection,
        "flange_margin": flange_margin,
        "flange_th": flange_th,
        "led_position": led_position,
        "led_type": led_type,
        "led_custom_shape": led_shape,
        "led_size_x": led_size_x,
        "led_size_y": led_size_y,
        "led_clearance": led_clearance,
        "led_pocket_depth": led_depth,
        "side_coupler_len": side_len,
        "side_coupler_wall": side_wall,
        "optical_tongue_th": optical_tongue_th,
        "holder_enabled": holder_enabled,
        "holder_fit_clearance": holder_fit_clearance,
        "holder_wall": holder_wall,
        "holder_base_th": holder_base_th,
        "holder_rim_h": holder_rim_h,
        "holder_full_bottom": holder_full_bottom,
        "holder_air_gap": holder_air_gap,
        "holder_lock_enabled": holder_lock_enabled,
        "holder_lock_size": holder_lock_size,
        "holder_lock_len": holder_lock_len,
        "holder_lock_h": holder_lock_h,
        "led_hole_d": legacy_out_d,
        "led_hole_depth": legacy_out_depth,
    }


def lightpipe_led_geometry(params: Mapping[str, Any]) -> dict[str, float | int | str]:
    """Geometria toru optycznego i osobnej czarnej oprawki LED.

    W B3L część CLEAR nie zawiera gniazda LED. Dla LED bocznej tworzy tylko
    krótki transparentny język. Czarne gniazdo i ekran świetlny należą do holdera.
    """
    p = normalize_lightpipe_params(params)
    pos = str(p["led_position"])
    shape = str(p["led_custom_shape"])
    pw = float(p["led_size_x"]) + 2.0 * float(p["led_clearance"])
    ph = float(p["led_size_y"]) + 2.0 * float(p["led_clearance"])
    mode = {"none": 0, "bottom_center": 1, "left": 2, "right": 3, "both_sides": 4}.get(pos, 0)
    shape_mode = 0 if shape == "round" else 1
    side_mode = mode in {2, 3, 4}
    # Język znajduje się tylko po stronie INSIDE. Minimalna grubość użytkownika
    # jest zwiększana do wysokości gniazda LED, żeby nie dławić przekroju światła.
    tongue_th = max(float(p["optical_tongue_th"]), ph if side_mode else 0.0)
    tongue_y = max(float(p["insert_h"]), min(pw, float(p["insert_h"]) + 2.0)) if side_mode else float(p["insert_h"])
    clear_drop = tongue_th if side_mode else 0.0
    # Wydruk BLACK musi uwzględnić pełną wysokość bocznej oprawki, zwłaszcza
    # dla LED 5 mm, gdzie średnica gniazda jest większa niż sam język CLEAR.
    holder_side_drop = (max(tongue_th + float(p["holder_wall"]), ph + 2.0 * float(p["holder_wall"])) + 0.02) if side_mode else float(p["holder_base_th"])
    bottom_h = (float(p["led_pocket_depth"]) + float(p["holder_wall"])) if mode == 1 else 0.0
    holder_drop = max(float(p["holder_base_th"]) + bottom_h, holder_side_drop)
    return {
        "position": pos, "mode": mode, "shape": shape, "shape_mode": shape_mode,
        "pocket_w": pw, "pocket_h": ph, "pocket_depth": float(p["led_pocket_depth"]),
        "side_len": float(p["side_coupler_len"]), "side_wall": float(p["side_coupler_wall"]),
        "tongue_th": tongue_th, "tongue_y": tongue_y,
        "side_h": tongue_th, "side_drop": clear_drop,
        "clear_print_shift": clear_drop, "holder_print_shift": holder_drop,
        "holder_enabled": 1 if bool(p["holder_enabled"]) else 0,
    }


def resolve_lightpipe_params(members: Iterable[Mapping[str, Any]]) -> dict[str, float | str]:
    for item in members:
        candidate = item.get("lightpipe_params") if isinstance(item, Mapping) else None
        if isinstance(candidate, Mapping) and candidate:
            return normalize_lightpipe_params(candidate)
    return normalize_lightpipe_params(None)


def opening_geometry(params: Mapping[str, Any]) -> tuple[float, float, float]:
    p = normalize_lightpipe_params(params)
    c = float(p["clearance"])
    w = float(p["insert_w"]) + 2.0 * c
    h = float(p["insert_h"]) + 2.0 * c
    r = min(float(p["corner_r"]) + c, min(w, h) / 2.0 - 1e-6)
    return w, h, max(0.0, r)


def wall_thickness_for_lightpipe(project_params: Mapping[str, Any], wall: str) -> float:
    # W1746B3J: w konstrukcji „2 połówki poziome” light-pipe na LID przechodzi
    # przez rzeczywisty dach górnej połówki, a nie przez historyczne ``lid_th``.
    wall_key = _wall_key(wall) if "_wall_key" in globals() else str(wall or "").strip().lower()
    if wall_key == "lid":
        mode = str(project_params.get("shell_construction_mode", "") or "").strip().lower()
        if "2 połówki" in mode or "2 polowki" in mode or "two halves" in mode:
            try:
                return max(0.2, float(project_params.get("shell_upper_top_th", project_params.get("lid_th", 2.0))))
            except (TypeError, ValueError):
                pass
    return max(0.2, support_thickness_for_wall(project_params, wall))


def _standalone_modules_scad(params: Mapping[str, Any], wall_thickness: float, *, fn: int = 64) -> str:
    """Wspólne moduły SCAD dla przezroczystej wkładki i czarnego holdera."""
    p = normalize_lightpipe_params(params)
    g = lightpipe_led_geometry(p)
    w = float(p["insert_w"]); h = float(p["insert_h"]); r = float(p["corner_r"])
    margin = float(p["flange_margin"]); flange_th = float(p["flange_th"])
    shaft_h = max(0.2, float(wall_thickness)) + float(p["outside_projection"])
    fw = w + 2.0 * margin; fh = h + 2.0 * margin
    fr = min(r + margin, min(fw, fh) / 2.0 - 1e-6)
    mode = int(g["mode"]); shape_mode = int(g["shape_mode"])
    pw = float(g["pocket_w"]); ph = float(g["pocket_h"])
    depth = float(g["pocket_depth"]); side_len = float(g["side_len"])
    tongue_th = float(g["tongue_th"]); tongue_y = float(g["tongue_y"])
    fit = float(p["holder_fit_clearance"]); hw = float(p["holder_wall"])
    base_th = float(p["holder_base_th"]); rim_h = float(p["holder_rim_h"]); full_bottom = 1 if bool(p["holder_full_bottom"]) else 0; air_gap = float(p["holder_air_gap"])
    lock_enabled = 1 if bool(p["holder_lock_enabled"]) else 0
    lock_size = float(p["holder_lock_size"]); lock_len = float(p["holder_lock_len"]); lock_h = float(p["holder_lock_h"])
    return f'''// CaseLab 3D W1746B3P — LIGHTPIPE_CLEAR + LED_HOLDER_BLACK
$fn={max(16, int(fn))};
EPS=0.02;

module rr2d(w,h,r) {{
    rr=max(0,min(r,min(w,h)/2-0.001));
    if (rr<=0.001) square([w,h],center=true);
    else offset(r=rr) square([max(0.001,w-2*rr),max(0.001,h-2*rr)],center=true);
}}

module lightpipe_clear() {{
    fw={fw:.6f}; fh={fh:.6f}; flange_th={flange_th:.6f}; side_len={side_len:.6f};
    tongue_th={tongue_th:.6f}; tongue_y={tongue_y:.6f}; led_mode={mode};
    union() {{
        linear_extrude(height=flange_th) rr2d(fw,fh,{fr:.6f});
        translate([0,0,{flange_th-0.02:.6f}])
            linear_extrude(height={shaft_h+0.02:.6f}) rr2d({w:.6f},{h:.6f},{r:.6f});
        // Krótkie transparentne sprzęgło; LED siedzi wyłącznie w BLACK holderze.
        if (led_mode==2 || led_mode==4)
            translate([-fw/2-side_len/2+0.01,0,-tongue_th/2+0.01]) cube([side_len+0.02,tongue_y,tongue_th+0.02],center=true);
        if (led_mode==3 || led_mode==4)
            translate([ fw/2+side_len/2-0.01,0,-tongue_th/2+0.01]) cube([side_len+0.02,tongue_y,tongue_th+0.02],center=true);
    }}
}}

module side_holder(right_side, fw, side_len, tongue_y, tongue_th, pocket_w, pocket_h, led_depth, led_shape, hw, fit) {{
    socket_extra=max(0.4,led_depth)+hw;
    housing_len=side_len+socket_extra;
    housing_y=max(tongue_y+2*(hw+max(0,fit)),pocket_w+2*hw);
    housing_z=max(tongue_th+hw,pocket_h+2*hw);
    // B3L: celowe wejście holdera pod czarną płytę bazową. Bez tego duże
    // gniazdo (np. LED 5 mm) mogło odciąć boczny moduł od reszty holdera.
    mount_overlap=hw+0.04;
    housing_total=housing_len+mount_overlap;
    zc=-housing_z/2-0.01;
    difference() {{
        if (right_side)
            translate([fw/2+(housing_len-mount_overlap)/2,0,zc]) cube([housing_total,housing_y,housing_z],center=true);
        else
            translate([-fw/2-(housing_len-mount_overlap)/2,0,zc]) cube([housing_total,housing_y,housing_z],center=true);
        // Kanał na CLEAR język. Holder opiera się na kołnierzu i obejmuje sprzęgło.
        cavity_y=max(0.2,tongue_y+2*fit);
        cavity_z=max(0.2,tongue_th+fit);
        if (right_side)
            translate([fw/2+side_len/2,0,-cavity_z/2+0.06]) cube([side_len+2*EPS,cavity_y,cavity_z+0.12],center=true);
        else
            translate([-fw/2-side_len/2,0,-cavity_z/2+0.06]) cube([side_len+2*EPS,cavity_y,cavity_z+0.12],center=true);
        // Gniazdo LED dochodzi do czoła transparentnego sprzęgła.
        socket_len=socket_extra+EPS;
        led_z=-tongue_th/2;
        if (right_side) {{
            x0=fw/2+housing_len+EPS;
            if (led_shape==0) translate([x0,0,led_z]) rotate([0,-90,0]) cylinder(d=pocket_w,h=socket_len+EPS);
            else translate([x0-socket_len-EPS,-pocket_w/2,led_z-pocket_h/2]) cube([socket_len+EPS,pocket_w,pocket_h]);
        }} else {{
            x0=-fw/2-housing_len-EPS;
            if (led_shape==0) translate([x0,0,led_z]) rotate([0,90,0]) cylinder(d=pocket_w,h=socket_len+EPS);
            else translate([x0,-pocket_w/2,led_z-pocket_h/2]) cube([socket_len+EPS,pocket_w,pocket_h]);
        }}
    }}
}}

module bottom_led_holder(pocket_w,pocket_h,led_depth,led_shape,hw,base_th) {{
    hh=max(0.4,led_depth)+hw;
    if (led_shape==0) {{
        difference() {{
            translate([0,0,-base_th-hh]) cylinder(d=pocket_w+2*hw,h=hh+EPS);
            translate([0,0,-base_th-hh-EPS]) cylinder(d=pocket_w,h=hh+2*EPS);
        }}
    }} else {{
        difference() {{
            translate([-(pocket_w+2*hw)/2,-(pocket_h+2*hw)/2,-base_th-hh]) cube([pocket_w+2*hw,pocket_h+2*hw,hh+EPS]);
            translate([-pocket_w/2,-pocket_h/2,-base_th-hh-EPS]) cube([pocket_w,pocket_h,hh+2*EPS]);
        }}
    }}
}}

module led_holder_black() {{
    fw={fw:.6f}; fh={fh:.6f}; fr={fr:.6f}; w={w:.6f}; h={h:.6f}; r={r:.6f};
    base_th={base_th:.6f}; rim_h={rim_h:.6f}; hw={hw:.6f}; fit={fit:.6f};
    side_len={side_len:.6f}; tongue_y={tongue_y:.6f}; tongue_th={tongue_th:.6f};
    pocket_w={pw:.6f}; pocket_h={ph:.6f}; led_depth={depth:.6f}; led_mode={mode}; led_shape={shape_mode};
    holder_outer_w=fw+2*hw; holder_outer_h=fh+2*hw;
    lock_enabled={lock_enabled}; lock_size={lock_size:.6f}; lock_len={lock_len:.6f}; lock_h={lock_h:.6f};
    holder_full_bottom={full_bottom}; holder_air_gap={air_gap:.6f};
    flange_cavity_w=max(0.2,fw+2*fit); flange_cavity_h=max(0.2,fh+2*fit);
    aperture_w=w+2*max(0.05,fit); aperture_h=h+2*max(0.05,fit);
    cup_w=max(aperture_w, flange_cavity_w-2*max(hw*0.55,0.30));
    cup_h=max(aperture_h, flange_cavity_h-2*max(hw*0.55,0.30));
    cup_r=min(max(0,r+max(0.05,fit)), min(cup_w,cup_h)/2-0.001);
    difference() {{
        union() {{
            // Czarna płyta ekranująca pod kołnierzem CLEAR.
            translate([0,0,-base_th]) linear_extrude(height=base_th+EPS) rr2d(holder_outer_w,holder_outer_h,min(fr+hw,min(holder_outer_w,holder_outer_h)/2-0.001));
            // Pierścień ustalający holdera wokół przezroczystego kołnierza.
            translate([0,0,-EPS]) difference() {{
                linear_extrude(height=rim_h+EPS) rr2d(holder_outer_w,holder_outer_h,min(fr+hw,min(holder_outer_w,holder_outer_h)/2-0.001));
                translate([0,0,-EPS]) linear_extrude(height=rim_h+3*EPS)
                    rr2d(flange_cavity_w,flange_cavity_h,min(max(0,fr+fit),min(flange_cavity_w,flange_cavity_h)/2-0.001));
            }}
            // Cztery lokalne wypustki zatrzaskowe. Przy domyślnym luzie 0,10 mm
            // wchodzą tylko ok. 0,08 mm w obrys kołnierza CLEAR, więc holder daje się
            // wsunąć, ale nie odpada samoczynnie.
            if (lock_enabled && lock_size>0) {{
                lock_z=max(0, min(rim_h-lock_h, (rim_h-lock_h)/2));
                translate([ flange_cavity_w/2-lock_size/2,0,lock_z]) cube([lock_size,lock_len,lock_h]);
                translate([-flange_cavity_w/2-lock_size/2,0,lock_z]) cube([lock_size,lock_len,lock_h]);
                translate([0, flange_cavity_h/2-lock_size/2,lock_z]) cube([lock_len,lock_size,lock_h]);
                translate([0,-flange_cavity_h/2-lock_size/2,lock_z]) cube([lock_len,lock_size,lock_h]);
            }}
            if (led_mode==1) bottom_led_holder(pocket_w,pocket_h,led_depth,led_shape,hw,base_th);
            if (led_mode==2 || led_mode==4) side_holder(false,fw,side_len,tongue_y,tongue_th,pocket_w,pocket_h,led_depth,led_shape,hw,fit);
            if (led_mode==3 || led_mode==4) side_holder(true, fw,side_len,tongue_y,tongue_th,pocket_w,pocket_h,led_depth,led_shape,hw,fit);
        }}
        // Komora optyczna pod CLEAR. Dla LED bocznej zostawia pełne czarne dno
        // i tylko górną wanienkę z warstwą powietrza; dla LED od spodu pozostaje
        // przelot do gniazda LED.
        if (holder_full_bottom && led_mode != 1) {{
            pocket_hh=max(0, min(base_th-0.20, holder_air_gap));
            if (pocket_hh>0.001)
                translate([0,0,-pocket_hh-EPS]) linear_extrude(height=pocket_hh+2*EPS)
                    rr2d(cup_w,cup_h,cup_r);
        }} else {{
            translate([0,0,-base_th-EPS]) linear_extrude(height=base_th+3*EPS)
                rr2d(aperture_w,aperture_h,min(r+max(0.05,fit),min(aperture_w,aperture_h)/2-0.001));
        }}
    }}
}}
'''


def make_lightpipe_scad(params: Mapping[str, Any], wall_thickness: float, *, fn: int = 64) -> str:
    """Samodzielny SCAD LIGHTPIPE_CLEAR, gotowy do druku transparentnym filamentem."""
    p = normalize_lightpipe_params(params)
    g = lightpipe_led_geometry(p)
    return _standalone_modules_scad(p, wall_thickness, fn=fn) + f'''
// CLEAR osobno.
translate([0,0,{float(g["clear_print_shift"]):.6f}]) lightpipe_clear();
'''


def make_lightpipe_holder_scad(params: Mapping[str, Any], wall_thickness: float, *, fn: int = 64) -> str:
    """Samodzielny SCAD LED_HOLDER_BLACK, gotowy do druku czarnym filamentem."""
    p = normalize_lightpipe_params(params)
    g = lightpipe_led_geometry(p)
    return _standalone_modules_scad(p, wall_thickness, fn=fn) + f'''
// BLACK holder osobno.
translate([0,0,{float(g["holder_print_shift"]):.6f}]) led_holder_black();
'''


def make_lightpipe_pair_scad(params: Mapping[str, Any], wall_thickness: float, *, fn: int = 64) -> str:
    """Podgląd montażowy obu części z rozróżnieniem kolorów."""
    p = normalize_lightpipe_params(params)
    g = lightpipe_led_geometry(p)
    shift = max(float(g["clear_print_shift"]), float(g["holder_print_shift"]))
    holder = 'color("#202020") led_holder_black();' if bool(p["holder_enabled"]) else '// holder wyłączony'
    return _standalone_modules_scad(p, wall_thickness, fn=fn) + f'''
translate([0,0,{shift:.6f}]) {{
    color("LightCyan",0.78) lightpipe_clear();
    {holder}
}}
'''


def _enabled(item: Mapping[str, Any]) -> bool:
    value = item.get("enabled", True)
    if isinstance(value, str):
        return value.strip().lower() not in {"0", "false", "nie", "no", "off", ""}
    return bool(value)


def _wall_key(value: Any) -> str:
    wall = str(value or "lid").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "top": "lid", "cover": "lid", "pokrywka": "lid",
        "dno": "bottom", "spod": "bottom", "spód": "bottom",
    }
    wall = aliases.get(wall, wall)
    if wall.endswith("_inside"):
        wall = wall[:-7]
    return wall


def collect_lightpipe_instances(project_params: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Zwróć po jednym rekordzie na aktywną kontrolkę light-pipe w projekcie.

    Źródłem pozycji jest człon ``lightpipe_opening``. Dla starszego zapisu bez
    jawnej roli akceptowany jest dowolny człon zawierający ``lightpipe_params``.
    """
    raw = project_params.get("holes")
    if not isinstance(raw, list):
        raw = project_params.get("hole_items")
    if not isinstance(raw, list):
        return []

    chosen: dict[str, tuple[int, Mapping[str, Any]]] = {}
    order: list[str] = []
    for idx, item in enumerate(raw):
        if not isinstance(item, Mapping) or not _enabled(item):
            continue
        lp = item.get("lightpipe_params")
        role = str(item.get("group_role") or "").strip().lower()
        kind = str(lp.get("kind") if isinstance(lp, Mapping) else "").strip().lower()
        if role != "lightpipe_opening" and kind != LIGHTPIPE_KIND:
            continue
        key = str(
            item.get("group_id")
            or item.get("preset_instance_id")
            or item.get("_core_id")
            or item.get("_constraint_id")
            or f"lightpipe:{idx}"
        )
        priority = 2 if role == "lightpipe_opening" else 1
        if key not in chosen:
            order.append(key)
            chosen[key] = (priority, item)
        elif priority > chosen[key][0]:
            chosen[key] = (priority, item)

    out: list[dict[str, Any]] = []
    for key in order:
        item = chosen[key][1]
        p = normalize_lightpipe_params(item.get("lightpipe_params") if isinstance(item.get("lightpipe_params"), Mapping) else None)
        out.append({
            "key": key,
            "name": str(item.get("group_name") or item.get("name") or "Kontrolka light-pipe"),
            "wall": _wall_key(item.get("wall") or item.get("side") or item.get("target") or "lid"),
            "x": _f(item.get("x"), 0.0),
            "y": _f(item.get("y"), 0.0),
            "z": _f(item.get("z"), 0.0),
            "rotate": _f(item.get("rotate", item.get("rotation_deg", item.get("rotation", 0.0))), 0.0),
            "params": p,
        })
    return out


def has_lightpipe_instances(project_params: Mapping[str, Any]) -> bool:
    return bool(collect_lightpipe_instances(project_params))


def _two_halves(project_params: Mapping[str, Any]) -> bool:
    mode = str(project_params.get("shell_construction_mode", "") or "").strip().lower()
    return "2 połówki" in mode or "2 polowki" in mode or "two halves" in mode


def _integrated_panel(project_params: Mapping[str, Any], side: str) -> bool:
    mode = str(project_params.get(f"{side}_panel_mount", "") or "").strip().lower()
    return mode == "scalony — udawany panel w ścianie" or "udawany panel" in mode


def lightpipe_host_counts(project_params: Mapping[str, Any]) -> dict[str, int]:
    """Liczba wkładek przypisanych do dolnej/górnej części złożenia."""
    split = _f(project_params.get("shell_split_z"), _f(project_params.get("case_h"), 30.0) / 2.0)
    two = _two_halves(project_params)
    result = {"body": 0, "lid": 0}
    for inst in collect_lightpipe_instances(project_params):
        wall = str(inst["wall"])
        upper = wall == "lid"
        if wall in {"panel_front", "panel_back"}:
            side = "front" if wall.endswith("front") else "back"
            # Panel scalony należy w tej linii CaseLab w całości do dolnego BODY.
            upper = False if _integrated_panel(project_params, side) else False
        elif two and wall in {"front", "back", "left", "right"}:
            upper = float(inst["z"]) >= split
        elif wall == "bottom":
            upper = False
        result["lid" if upper else "body"] += 1
    return result


def _fmt(v: Any) -> str:
    return f"{float(v):.6f}"


def _shape_args(p: Mapping[str, Any], th: float) -> str:
    """Argumenty wspólne modułów CLEAR/BLACK w projekcie SCAD."""
    g = lightpipe_led_geometry(p)
    return (
        f"{_fmt(p['insert_w'])},{_fmt(p['insert_h'])},{_fmt(p['corner_r'])},{_fmt(th)},"
        f"{_fmt(p['outside_projection'])},{_fmt(p['flange_margin'])},{_fmt(p['flange_th'])},"
        f"{int(g['mode'])},{int(g['shape_mode'])},{_fmt(g['pocket_w'])},{_fmt(g['pocket_h'])},"
        f"{_fmt(g['pocket_depth'])},{_fmt(g['side_len'])},{_fmt(g['tongue_th'])},{_fmt(g['tongue_y'])},"
        f"{_fmt(p['holder_fit_clearance'])},{_fmt(p['holder_wall'])},{_fmt(p['holder_base_th'])},{_fmt(p['holder_rim_h'])},"
        f"{1 if bool(p['holder_lock_enabled']) else 0},{_fmt(p['holder_lock_size'])},{_fmt(p['holder_lock_len'])},{_fmt(p['holder_lock_h'])}"
    )


def _print_shift_for_params(p: Mapping[str, Any], part: str = "clear") -> float:
    g = lightpipe_led_geometry(p)
    return float(g["holder_print_shift"] if part == "holder" else g["clear_print_shift"])


def _shape_call(inst: Mapping[str, Any], part: str = "clear") -> str:
    p = inst["params"]
    th = wall_thickness_for_lightpipe(inst.get("project_params", {}), str(inst["wall"]))
    module = "caselab_lightpipe_holder_shape" if part == "holder" else "caselab_lightpipe_clear_shape"
    return module + "(" + _shape_args(p, th) + ");"


def _mounted_call(project_params: Mapping[str, Any], inst: Mapping[str, Any], *, upper_local: bool, part: str = "clear") -> str:
    """Wywołanie bryły w lokalnym układzie dolnej albo górnej części."""
    p = inst["params"]
    wall = str(inst["wall"])
    W = _f(project_params.get("case_w"), 70.0)
    L = _f(project_params.get("case_l"), 90.0)
    H = _f(project_params.get("case_h"), 30.0)
    split = _f(project_params.get("shell_split_z"), H / 2.0)
    upper_h = max(H - split, 0.01)
    two = _two_halves(project_params)
    flange = float(p["flange_th"])
    th = wall_thickness_for_lightpipe(project_params, wall)
    x = float(inst["x"]); y = float(inst["y"]); z = float(inst["z"])
    a = float(inst["rotate"])

    # Dla członów górnej połówki współrzędna Z musi być lokalna względem split.
    zc = z - split if (two and upper_local and wall != "lid") else z
    if wall == "lid":
        inner = (upper_h - th) if two else 0.0
        origin = (x, y, inner - flange)
        basis = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
        angle = a
    elif wall == "bottom":
        inner = _f(project_params.get("bottom"), th)
        origin = (x, y, inner + flange)
        basis = ((1, 0, 0), (0, -1, 0), (0, 0, -1))
        angle = -a
    elif wall in {"front", "panel_front"}:
        inner = -L / 2.0 + th
        origin = (x, inner + flange, zc)
        basis = ((1, 0, 0), (0, 0, 1), (0, -1, 0))
        angle = a
    elif wall in {"back", "panel_back"}:
        inner = L / 2.0 - th
        origin = (x, inner - flange, zc)
        basis = ((1, 0, 0), (0, 0, -1), (0, 1, 0))
        angle = -a
    elif wall == "left":
        inner = -W / 2.0 + th
        origin = (inner + flange, y, zc)
        basis = ((0, 1, 0), (0, 0, -1), (-1, 0, 0))
        angle = -a
    elif wall == "right":
        inner = W / 2.0 - th
        origin = (inner - flange, y, zc)
        basis = ((0, 1, 0), (0, 0, 1), (1, 0, 0))
        angle = a
    else:
        # Nieznana powierzchnia: pomijamy montaż, ale część pozostaje dostępna
        # w lightpipe_print_set() jako osobny wydruk.
        return ""

    u, v, n = basis
    ox, oy, oz = origin
    matrix = (
        f"[[{u[0]},{v[0]},{n[0]},{_fmt(ox)}],"
        f"[{u[1]},{v[1]},{n[1]},{_fmt(oy)}],"
        f"[{u[2]},{v[2]},{n[2]},{_fmt(oz)}],[0,0,0,1]]"
    )
    module = "caselab_lightpipe_holder_shape" if part == "holder" else "caselab_lightpipe_clear_shape"
    call = (
        f"multmatrix({matrix}) rotate([0,0,{_fmt(angle)}]) "
        + module + "(" + _shape_args(p, th) + ");"
    )
    return call


def make_project_lightpipe_scad(project_params: Mapping[str, Any]) -> str:
    """SCAD obu części light-pipe do assembly, cache i osobnych wydruków."""
    instances = collect_lightpipe_instances(project_params)
    two = _two_halves(project_params)
    H = _f(project_params.get("case_h"), 30.0)
    split = _f(project_params.get("shell_split_z"), H / 2.0)
    counts = lightpipe_host_counts(project_params)

    clear_body_calls: list[str] = []
    clear_lid_calls: list[str] = []
    holder_body_calls: list[str] = []
    holder_lid_calls: list[str] = []
    clear_print_items: list[tuple[float, float, str]] = []
    holder_print_items: list[tuple[float, float, str]] = []

    for inst0 in instances:
        inst = dict(inst0)
        inst["project_params"] = project_params
        wall = str(inst["wall"])
        upper = wall == "lid"
        if wall in {"panel_front", "panel_back", "bottom"}:
            upper = False
        elif two and wall in {"front", "back", "left", "right"}:
            upper = float(inst["z"]) >= split

        clear_call = _mounted_call(project_params, inst, upper_local=upper, part="clear")
        if clear_call:
            (clear_lid_calls if upper else clear_body_calls).append("    " + clear_call)
        p = inst["params"]
        if bool(p.get("holder_enabled", True)):
            holder_call = _mounted_call(project_params, inst, upper_local=upper, part="holder")
            if holder_call:
                (holder_lid_calls if upper else holder_body_calls).append("    " + holder_call)

        th = wall_thickness_for_lightpipe(project_params, wall)
        g = lightpipe_led_geometry(p)
        fw = float(p["insert_w"]) + 2.0 * float(p["flange_margin"])
        fh = float(p["insert_h"]) + 2.0 * float(p["flange_margin"])
        side_count = 2 if int(g["mode"]) == 4 else (1 if int(g["mode"]) in {2, 3} else 0)
        clear_w = fw + side_count * float(g["side_len"])
        clear_h = max(fh, float(g["tongue_y"]))
        clear_shape = f"translate([0,0,{_fmt(g['clear_print_shift'])}]) caselab_lightpipe_clear_shape(" + _shape_args(p, th) + ");"
        clear_print_items.append((clear_w, clear_h, clear_shape))

        if bool(p.get("holder_enabled", True)):
            hw = float(p["holder_wall"])
            holder_w = fw + 2 * hw + side_count * (float(g["side_len"]) + float(g["pocket_depth"]) + hw)
            holder_h = max(fh + 2 * hw, float(g["pocket_w"]) + 2 * hw)
            holder_shape = f"translate([0,0,{_fmt(g['holder_print_shift'])}]) caselab_lightpipe_holder_shape(" + _shape_args(p, th) + ");"
            holder_print_items.append((holder_w, holder_h, holder_shape))

    def layout(items: list[tuple[float, float, str]], *, gap: float = 6.0) -> str:
        centers = []
        cursor = 0.0
        for ww, _hh, _shape in items:
            centers.append(cursor + ww / 2.0)
            cursor += ww + gap
        total = max(0.0, cursor - gap)
        calls = []
        for cx, (_ww, _hh, shape) in zip(centers, items):
            calls.append(f"    translate([{_fmt(cx-total/2.0)},0,0]) {shape}")
        return "\n".join(calls) if calls else "    // brak aktywnych części"

    clear_body_src = "\n".join(clear_body_calls) if clear_body_calls else "    // brak CLEAR w BODY"
    clear_lid_src = "\n".join(clear_lid_calls) if clear_lid_calls else "    // brak CLEAR w LID"
    holder_body_src = "\n".join(holder_body_calls) if holder_body_calls else "    // brak BLACK holder w BODY"
    holder_lid_src = "\n".join(holder_lid_calls) if holder_lid_calls else "    // brak BLACK holder w LID"
    clear_print_src = layout(clear_print_items)
    holder_print_src = layout(holder_print_items)
    clear_lid_assembly = (
        f"    translate([0,0,{_fmt(split)}]) lightpipe_lid_part();"
        if two else f"    translate([0,0,{_fmt(H)}]) lightpipe_lid_part();"
    )
    holder_lid_assembly = (
        f"    translate([0,0,{_fmt(split)}]) lightpipe_holder_lid_part();"
        if two else f"    translate([0,0,{_fmt(H)}]) lightpipe_holder_lid_part();"
    )

    return f'''// W1746B3P — LIGHTPIPE_CLEAR + LED_HOLDER_BLACK
lightpipe_count = {len(instances)};
lightpipe_body_count = {counts['body']};
lightpipe_lid_count = {counts['lid']};

module caselab_lightpipe_rr2d(w,h,r) {{
    rr=max(0,min(r,min(w,h)/2-0.001));
    if (rr<=0.001) square([w,h],center=true);
    else offset(r=rr) square([max(0.001,w-2*rr),max(0.001,h-2*rr)],center=true);
}}

module caselab_lightpipe_clear_shape(w,h,r,wall_th,projection,flange_margin,flange_th,led_mode,led_shape,led_w,led_h,led_depth,side_len,tongue_th,tongue_y,holder_fit,holder_wall,holder_base_th,holder_rim_h,holder_lock_enabled,holder_lock_size,holder_lock_len,holder_lock_h) {{
    shaft_h=max(0.2,wall_th)+max(0,projection);
    fw=w+2*max(0.2,flange_margin);
    fh=h+2*max(0.2,flange_margin);
    fr=min(r+max(0.2,flange_margin),min(fw,fh)/2-0.001);
    union() {{
        linear_extrude(height=max(0.2,flange_th)) caselab_lightpipe_rr2d(fw,fh,fr);
        translate([0,0,max(0.2,flange_th)-0.02])
            linear_extrude(height=shaft_h+0.02) caselab_lightpipe_rr2d(w,h,r);
        if (led_mode==2 || led_mode==4)
            translate([-fw/2-side_len/2+0.01,0,-tongue_th/2+0.01]) cube([side_len+0.02,tongue_y,tongue_th+0.02],center=true);
        if (led_mode==3 || led_mode==4)
            translate([ fw/2+side_len/2-0.01,0,-tongue_th/2+0.01]) cube([side_len+0.02,tongue_y,tongue_th+0.02],center=true);
    }}
}}

module caselab_lightpipe_side_holder(right_side,fw,side_len,tongue_y,tongue_th,pocket_w,pocket_h,led_depth,led_shape,hw,fit) {{
    socket_extra=max(0.4,led_depth)+hw;
    housing_len=side_len+socket_extra;
    housing_y=max(tongue_y+2*(hw+max(0,fit)),pocket_w+2*hw);
    housing_z=max(tongue_th+hw,pocket_h+2*hw);
    mount_overlap=hw+0.04;
    housing_total=housing_len+mount_overlap;
    zc=-housing_z/2-0.01;
    difference() {{
        if (right_side) translate([fw/2+(housing_len-mount_overlap)/2,0,zc]) cube([housing_total,housing_y,housing_z],center=true);
        else translate([-fw/2-(housing_len-mount_overlap)/2,0,zc]) cube([housing_total,housing_y,housing_z],center=true);
        cavity_y=max(0.2,tongue_y+2*fit);
        cavity_z=max(0.2,tongue_th+fit);
        if (right_side) translate([fw/2+side_len/2,0,-cavity_z/2+0.06]) cube([side_len+0.04,cavity_y,cavity_z+0.12],center=true);
        else translate([-fw/2-side_len/2,0,-cavity_z/2+0.06]) cube([side_len+0.04,cavity_y,cavity_z+0.12],center=true);
        socket_len=socket_extra+0.02;
        led_z=-tongue_th/2;
        if (right_side) {{
            x0=fw/2+housing_len+0.02;
            if (led_shape==0) translate([x0,0,led_z]) rotate([0,-90,0]) cylinder(d=pocket_w,h=socket_len+0.02);
            else translate([x0-socket_len-0.02,-pocket_w/2,led_z-pocket_h/2]) cube([socket_len+0.02,pocket_w,pocket_h]);
        }} else {{
            x0=-fw/2-housing_len-0.02;
            if (led_shape==0) translate([x0,0,led_z]) rotate([0,90,0]) cylinder(d=pocket_w,h=socket_len+0.02);
            else translate([x0,-pocket_w/2,led_z-pocket_h/2]) cube([socket_len+0.02,pocket_w,pocket_h]);
        }}
    }}
}}

module caselab_lightpipe_bottom_holder(pocket_w,pocket_h,led_depth,led_shape,hw,base_th) {{
    hh=max(0.4,led_depth)+hw;
    if (led_shape==0)
        difference() {{
            translate([0,0,-base_th-hh]) cylinder(d=pocket_w+2*hw,h=hh+0.02);
            translate([0,0,-base_th-hh-0.02]) cylinder(d=pocket_w,h=hh+0.04);
        }}
    else
        difference() {{
            translate([-(pocket_w+2*hw)/2,-(pocket_h+2*hw)/2,-base_th-hh]) cube([pocket_w+2*hw,pocket_h+2*hw,hh+0.02]);
            translate([-pocket_w/2,-pocket_h/2,-base_th-hh-0.02]) cube([pocket_w,pocket_h,hh+0.04]);
        }}
}}

module caselab_lightpipe_holder_shape(w,h,r,wall_th,projection,flange_margin,flange_th,led_mode,led_shape,led_w,led_h,led_depth,side_len,tongue_th,tongue_y,holder_fit,holder_wall,holder_base_th,holder_rim_h,holder_lock_enabled,holder_lock_size,holder_lock_len,holder_lock_h) {{
    fw=w+2*max(0.2,flange_margin);
    fh=h+2*max(0.2,flange_margin);
    fr=min(r+max(0.2,flange_margin),min(fw,fh)/2-0.001);
    hw=max(0.45,holder_wall);
    how=fw+2*hw;
    hoh=fh+2*hw;
    fit=max(-0.15,holder_fit);
    fcw=max(0.2,fw+2*fit);
    fch=max(0.2,fh+2*fit);
    aw=w+2*max(0.05,fit);
    ah=h+2*max(0.05,fit);
    difference() {{
        union() {{
            translate([0,0,-holder_base_th]) linear_extrude(height=holder_base_th+0.02)
                caselab_lightpipe_rr2d(how,hoh,min(fr+hw,min(how,hoh)/2-0.001));
            translate([0,0,-0.02]) difference() {{
                linear_extrude(height=holder_rim_h+0.02)
                    caselab_lightpipe_rr2d(how,hoh,min(fr+hw,min(how,hoh)/2-0.001));
                translate([0,0,-0.02]) linear_extrude(height=holder_rim_h+0.06)
                    caselab_lightpipe_rr2d(fcw,fch,min(max(0,fr+fit),min(fcw,fch)/2-0.001));
            }}
            if (holder_lock_enabled>0 && holder_lock_size>0) {{
                lz=max(0,min(holder_rim_h-holder_lock_h,(holder_rim_h-holder_lock_h)/2));
                translate([ fcw/2-holder_lock_size/2,0,lz]) cube([holder_lock_size,holder_lock_len,holder_lock_h]);
                translate([-fcw/2-holder_lock_size/2,0,lz]) cube([holder_lock_size,holder_lock_len,holder_lock_h]);
                translate([0, fch/2-holder_lock_size/2,lz]) cube([holder_lock_len,holder_lock_size,holder_lock_h]);
                translate([0,-fch/2-holder_lock_size/2,lz]) cube([holder_lock_len,holder_lock_size,holder_lock_h]);
            }}
            if (led_mode==1)
                caselab_lightpipe_bottom_holder(led_w,led_h,led_depth,led_shape,hw,holder_base_th);
            if (led_mode==2 || led_mode==4)
                caselab_lightpipe_side_holder(false,fw,side_len,tongue_y,tongue_th,led_w,led_h,led_depth,led_shape,hw,fit);
            if (led_mode==3 || led_mode==4)
                caselab_lightpipe_side_holder(true,fw,side_len,tongue_y,tongue_th,led_w,led_h,led_depth,led_shape,hw,fit);
        }}
        translate([0,0,-holder_base_th-0.02]) linear_extrude(height=holder_base_th+0.06)
            caselab_lightpipe_rr2d(aw,ah,min(r+max(0.05,fit),min(aw,ah)/2-0.001));
    }}
}}

// Alias kompatybilności: historyczny lightpipe oznacza część CLEAR.
module caselab_lightpipe_shape(w,h,r,wall_th,projection,flange_margin,flange_th,led_mode,led_shape,led_w,led_h,led_depth,side_len,tongue_th,tongue_y,holder_fit,holder_wall,holder_base_th,holder_rim_h,holder_lock_enabled,holder_lock_size,holder_lock_len,holder_lock_h) {{
    caselab_lightpipe_clear_shape(w,h,r,wall_th,projection,flange_margin,flange_th,led_mode,led_shape,led_w,led_h,led_depth,side_len,tongue_th,tongue_y,holder_fit,holder_wall,holder_base_th,holder_rim_h);
}}

module lightpipe_body_part() {{
{clear_body_src}
}}
module lightpipe_lid_part() {{
{clear_lid_src}
}}
module lightpipe_holder_body_part() {{
{holder_body_src}
}}
module lightpipe_holder_lid_part() {{
{holder_lid_src}
}}
module lightpipe_body_preview(alpha=0.82) {{
    color("LightCyan",alpha) lightpipe_body_part();
    color([0.06,0.06,0.06],0.96) lightpipe_holder_body_part();
}}
module lightpipe_lid_preview(alpha=0.82) {{
    color("LightCyan",alpha) lightpipe_lid_part();
    color([0.06,0.06,0.06],0.96) lightpipe_holder_lid_part();
}}

module lightpipe_assembly() {{
    lightpipe_body_part();
{clear_lid_assembly}
}}
module lightpipe_holder_assembly() {{
    lightpipe_holder_body_part();
{holder_lid_assembly}
}}
module lightpipe_complete_assembly() {{
    lightpipe_assembly();
    lightpipe_holder_assembly();
}}
module lightpipe_print_set() {{
{clear_print_src}
}}
module lightpipe_clear_print_set() {{ lightpipe_print_set(); }}
module lightpipe_holder_print_set() {{
{holder_print_src}
}}
module lightpipe_pair_print_set() {{
    translate([0,18,0]) lightpipe_clear_print_set();
    translate([0,-18,0]) lightpipe_holder_print_set();
}}
'''
