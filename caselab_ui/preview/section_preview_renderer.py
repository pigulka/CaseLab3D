"""Wydzielony renderer specjalizowanego trybu podglądu CaseLab 3D."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from .reference_layers import lipo_reference_state, pcb_reference_state

def draw_section_preview(app, params, axis="x"):
    """FIX261: techniczny przekrój X/Y. Nie zmienia modelu ani eksportu STL."""
    c = app.preview_canvas
    c.delete("all")
    app.preview_hitboxes = []
    wpx = max(c.winfo_width(), 560)
    hpx = max(c.winfo_height(), 420)
    cw = float(params.get("case_w", 1))
    cl = float(params.get("case_l", 1))
    ch = float(params.get("case_h", 1))
    bottom = float(params.get("bottom", 2))
    lid_th = float(params.get("lid_th", 2))
    wf = float(params.get("wall_front", 2))
    wb = float(params.get("wall_back", 2))
    wl = float(params.get("wall_left", 2))
    wr = float(params.get("wall_right", 2))
    pos = float(app.section_position_var.get()) if hasattr(app, "section_position_var") else 0.0
    limit = (cw if axis == "x" else cl) / 2.0
    pos = max(-limit, min(limit, pos))
    try:
        app.section_position_var.set(pos)
        app.section_position_text_var.set(f"{pos:.1f} mm")
        app.section_position_scale.configure(from_=-limit, to=limit)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    span = cl if axis == "x" else cw
    wall_a = wf if axis == "x" else wl
    wall_b = wb if axis == "x" else wr
    left = 70
    right = wpx - 45
    top = 72
    bottom_px = hpx - 75
    scale = min((right-left)/max(span + 12, 1), (bottom_px-top)/max(ch + lid_th + 12, 1))
    ox = (left + right) / 2
    z0 = bottom_px - 10
    def sx(v): return ox + v * scale
    def sz(v): return z0 - v * scale
    def rect(x1,z1,x2,z2, **kw): return c.create_rectangle(sx(x1), sz(z2), sx(x2), sz(z1), **kw)

    c.create_text(16, 14, anchor="nw", text=f"PRZEKRÓJ {axis.upper()} — płaszczyzna {axis.upper()} = {pos:.1f} mm", font=("Segoe UI", 13, "bold"), fill="#004b91")
    c.create_text(16, 40, anchor="nw", text="Podgląd techniczny wnętrza — bez wpływu na SCAD/STL", font=("Segoe UI", 9), fill="#555555")

    # body: dno i ściany przekroju
    half = span/2
    rect(-half, 0, half, bottom, fill="#d8dde3", outline="#303840", width=2)
    rect(-half, bottom, -half+wall_a, ch, fill="#c8d0d8", outline="#303840", width=2)
    rect(half-wall_b, bottom, half, ch, fill="#c8d0d8", outline="#303840", width=2)
    c.create_line(sx(-half), sz(ch), sx(half), sz(ch), fill="#707070", dash=(5,3))

    # lid and inner rim
    lid_style = str(params.get("lid_style", "flat"))
    rect(-half, ch, half, ch+lid_th, fill="#b8c8d8", outline="#24486b", width=2)
    if lid_style == "inner_rim":
        rim_h=float(params.get("lid_rim_h",5)); rim_w=float(params.get("lid_rim_wall",1.6)); gap=float(params.get("lid_gap",0.3))
        rect(-half+wall_a+gap, ch-rim_h, -half+wall_a+gap+rim_w, ch, fill="#9fb3c7", outline="#24486b")
        rect(half-wall_b-gap-rim_w, ch-rim_h, half-wall_b-gap, ch, fill="#9fb3c7", outline="#24486b")

    # FIX261B: wszystkie wysokości elementów wewnętrznych są liczone od
    # górnej powierzchni dna. Wcześniej PCB Z było rysowane od zera modelu,
    # a LiPo od dna, co wizualnie tworzyło fałszywą kolizję około 2 mm.
    inner_floor_z = bottom
    pcb_info = None
    lipo_info = None

    # Z100: przekrój uwzględnia również skonfigurowane referencje OFF.
    pcb_configured, pcb_enabled = pcb_reference_state(params)
    if pcb_configured:
        pcb_ref = not pcb_enabled
        px=float(params.get("pcb_board_x",0)); py=float(params.get("pcb_board_y",0)); pw=float(params.get("pcb_board_w",0)); pl=float(params.get("pcb_board_l",0)); pz=float(params.get("pcb_board_z",0)); pt=float(params.get("pcb_board_th",1.6)); pbot=max(float(params.get("pcb_components_bottom_h",0)),0); ptop=max(float(params.get("pcb_components_top_h",0)),0)
        intersects = abs(pos-(px if axis=="x" else py)) <= (pw if axis=="x" else pl)/2
        if intersects:
            center = py if axis=="x" else px
            length = pl if axis=="x" else pw
            laminate_bottom_abs = inner_floor_z + pz
            laminate_top_abs = laminate_bottom_abs + pt
            pcb_bottom_abs = laminate_bottom_abs - pbot
            pcb_top_abs = laminate_top_abs + ptop
            if pbot > 0:
                rect(center-length/2, pcb_bottom_abs, center+length/2, laminate_bottom_abs, fill="#8bb9e8", outline="#2b6396", width=1)
            rect(center-length/2, laminate_bottom_abs, center+length/2, laminate_top_abs, fill="#d1fae5" if pcb_ref else "#46a36a", outline="#9ca3af" if pcb_ref else "#176b3a", width=2)
            if ptop > 0:
                rect(center-length/2, laminate_top_abs, center+length/2, pcb_top_abs, fill="#f4b45f", outline="#a85b00", width=1)
            c.create_text(sx(center), sz(pcb_top_abs)+14, text="PCB — REFERENCJA OFF" if pcb_ref else "PCB — stos", fill="#6b7280" if pcb_ref else "#176b3a", font=("Segoe UI",9,"bold"))
            pcb_info = {
                "center": center, "length": length,
                "bottom_local": pz-pbot, "bottom_abs": pcb_bottom_abs,
                "top_abs": pcb_top_abs,
            }

            dim_x = min(center + length / 2 + max(span * 0.035, 3.0), half - 1.0)
            c.create_line(sx(dim_x), sz(pcb_bottom_abs), sx(dim_x), sz(pcb_top_abs), fill="#176b3a", width=2, arrow="both")
            total_h = pbot + pt + ptop
            c.create_text(
                sx(dim_x) + 7, (sz(pcb_bottom_abs) + sz(pcb_top_abs)) / 2,
                anchor="w", text=f"PCB razem {total_h:.2f} mm\n{pbot:.2f} + {pt:.2f} + {ptop:.2f}",
                fill="#176b3a", font=("Segoe UI", 8, "bold")
            )

    # FIX270A: słupki PCB przecinane przez aktualną płaszczyznę X/Y.
    # Walec w przekroju ma szerokość zależną od odległości płaszczyzny
    # od jego osi, dlatego nie rysujemy słupka, gdy cięcie go omija.
    if bool(params.get("body_posts", True)):
        try:
            post_d = max(float(params.get("post_d", 5.0)), 0.1)
            post_h = max(float(params.get("post_h", params.get("pcb_board_z", 0.0))), 0.0)
            post_offset = float(params.get("post_offset", 5.0))
            if str(params.get("post_position_mode", "auto narożniki")) == "ręczne XY":
                post_positions = [
                    ("FL", float(params.get("post_fl_x", 0)), float(params.get("post_fl_y", 0)), bool(params.get("post_enabled_fl", True))),
                    ("FR", float(params.get("post_fr_x", 0)), float(params.get("post_fr_y", 0)), bool(params.get("post_enabled_fr", True))),
                    ("BL", float(params.get("post_bl_x", 0)), float(params.get("post_bl_y", 0)), bool(params.get("post_enabled_bl", True))),
                    ("BR", float(params.get("post_br_x", 0)), float(params.get("post_br_y", 0)), bool(params.get("post_enabled_br", True))),
                ]
            else:
                post_positions = [
                    ("FL", -(cw / 2 - post_offset), -(cl / 2 - post_offset), bool(params.get("post_enabled_fl", True))),
                    ("FR",  (cw / 2 - post_offset), -(cl / 2 - post_offset), bool(params.get("post_enabled_fr", True))),
                    ("BL", -(cw / 2 - post_offset),  (cl / 2 - post_offset), bool(params.get("post_enabled_bl", True))),
                    ("BR",  (cw / 2 - post_offset),  (cl / 2 - post_offset), bool(params.get("post_enabled_br", True))),
                ]
            r = post_d / 2.0
            for post_id, px, py, enabled in post_positions:
                if not enabled or post_h <= 0:
                    continue
                plane_coord = px if axis == "x" else py
                display_coord = py if axis == "x" else px
                delta = abs(pos - plane_coord)
                if delta > r:
                    continue
                half_cut_w = max((r * r - delta * delta) ** 0.5, 0.08)
                rect(
                    display_coord - half_cut_w, inner_floor_z,
                    display_coord + half_cut_w, inner_floor_z + post_h,
                    fill="#d8b36a", outline="#7a4b00", width=2
                )
                c.create_text(
                    sx(display_coord), sz(inner_floor_z + post_h) - 7,
                    text=f"{post_id}  H={post_h:.1f}",
                    fill="#6b3f00", font=("Segoe UI", 8, "bold")
                )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # LiPo battery and pocket — także jako referencja OFF.
    lipo_configured, lipo_enabled = lipo_reference_state(params)
    if lipo_configured:
        lipo_ref = not lipo_enabled
        bx=float(params.get("battery_lipo_x",0)); by=float(params.get("battery_lipo_y",0)); bw=float(params.get("battery_lipo_w",0)); bl=float(params.get("battery_lipo_l",0)); bh=float(params.get("battery_lipo_h",0))
        intersects = abs(pos-(bx if axis=="x" else by)) <= (bw if axis=="x" else bl)/2
        if intersects:
            center = by if axis=="x" else bx
            length = bl if axis=="x" else bw
            z_bat = inner_floor_z
            battery_top_abs = z_bat + bh
            rect(center-length/2, z_bat, center+length/2, battery_top_abs, fill="#f5f3ff" if lipo_ref else "#f0b24a", outline="#a78bfa" if lipo_ref else "#9a5d00", width=2)
            c.create_text(sx(center), sz(z_bat+bh/2), text="LiPo REF OFF" if lipo_ref else "LiPo", fill="#7c3aed" if lipo_ref else "#5d3900", font=("Segoe UI",9,"bold"))

            pocket_top_local = bh
            pocket_top_abs = battery_top_abs
            if bool(params.get("battery_lipo_pocket_enabled", False)):
                gap=float(params.get("battery_lipo_pocket_gap",0.6)); wall=max(float(params.get("battery_lipo_pocket_wall",3)), 0.6); ph=max(float(params.get("battery_lipo_pocket_h",bh+3)), 1.0)
                outer_len=length+2*(gap+wall)
                roof_th=min(max(0.8, wall*0.65), 1.4)
                battery_space_h=max(bh+gap, 1.0)
                pocket_total_h=max(min(ph, battery_space_h+roof_th+0.6), battery_space_h+roof_th)
                pocket_top_local=max(pocket_total_h-bottom, 0.0)
                pocket_top_abs=inner_floor_z+pocket_top_local
                c.create_rectangle(sx(center-outer_len/2), sz(pocket_top_abs), sx(center+outer_len/2), sz(inner_floor_z), outline="#b56b00", width=2, dash=(4,2))
                c.create_line(sx(center-outer_len/2), sz(pocket_top_abs), sx(center+outer_len/2), sz(pocket_top_abs), fill="#b56b00", width=2)

            lipo_info = {
                "center": center, "length": length,
                "battery_top_local": bh,
                "battery_top_abs": battery_top_abs,
                "pocket_top_local": pocket_top_local,
                "pocket_top_abs": pocket_top_abs,
            }

    # FIX261B: jednoznaczna wizualizacja luzu LiPo/wnęka -> PCB.
    # Pas jest zielony dla dodatniego luzu, czerwony dla kolizji.
    if pcb_info and lipo_info:
        reference_top_local = lipo_info["pocket_top_local"]
        reference_top_abs = lipo_info["pocket_top_abs"]
        clearance = pcb_info["bottom_local"] - reference_top_local
        band_left = max(-half, max(pcb_info["center"]-pcb_info["length"]/2, lipo_info["center"]-lipo_info["length"]/2))
        band_right = min(half, min(pcb_info["center"]+pcb_info["length"]/2, lipo_info["center"]+lipo_info["length"]/2))
        if band_right <= band_left:
            band_left, band_right = -min(span*0.12, 8), min(span*0.12, 8)
        band_fill = "#b7efc5" if clearance >= 0 else "#ffb3b3"
        band_outline = "#198754" if clearance >= 0 else "#c62828"
        z_low = min(reference_top_abs, pcb_info["bottom_abs"])
        z_high = max(reference_top_abs, pcb_info["bottom_abs"])
        if abs(z_high-z_low) < 0.08:
            z_high = z_low + 0.08
        rect(band_left, z_low, band_right, z_high, fill=band_fill, outline=band_outline, width=2)
        arrow_x = band_right + min(max(span*0.035, 2.5), 5.0)
        c.create_line(sx(arrow_x), sz(reference_top_abs), sx(arrow_x), sz(pcb_info["bottom_abs"]), fill=band_outline, width=2, arrow="both")
        status_txt = "OK" if clearance >= 0 else "KOLIZJA"
        c.create_text(
            sx(arrow_x)+8, (sz(reference_top_abs)+sz(pcb_info["bottom_abs"]))/2,
            anchor="w", text=f"{clearance:.2f} mm  {status_txt}",
            fill=band_outline, font=("Segoe UI",9,"bold")
        )

        info_x = 16
        info_y = 63
        info_w = 250
        info_h = 72
        c.create_rectangle(info_x, info_y, info_x+info_w, info_y+info_h, fill="#f8fafc", outline=band_outline, width=2)
        c.create_text(info_x+10, info_y+8, anchor="nw", text="LUZ PIONOWY LiPo / PCB", font=("Segoe UI",9,"bold"), fill=band_outline)
        c.create_text(info_x+10, info_y+27, anchor="nw", text=f"Góra wnęki: {reference_top_local:.2f} mm", font=("Segoe UI",9), fill="#334155")
        c.create_text(info_x+10, info_y+43, anchor="nw", text=f"Spód PCB:     {pcb_info['bottom_local']:.2f} mm", font=("Segoe UI",9), fill="#334155")
        c.create_text(info_x+10, info_y+59, anchor="nw", text=f"Luz:          {clearance:.2f} mm — {status_txt}", font=("Segoe UI",9,"bold"), fill=band_outline)

    # reference cut plane note and axes
    c.create_line(sx(-half-4), sz(0), sx(half+4), sz(0), fill="#222222", width=2)
    c.create_line(sx(0), sz(-1), sx(0), sz(ch+lid_th+2), fill="#bbbbbb", dash=(2,3))
    c.create_text(sx(-half), sz(-2), anchor="n", text=("FRONT" if axis=="x" else "LEFT"), font=("Segoe UI",9,"bold"))
    c.create_text(sx(half), sz(-2), anchor="n", text=("BACK" if axis=="x" else "RIGHT"), font=("Segoe UI",9,"bold"))
    c.create_text(16, hpx-28, anchor="sw", text=f"Zakres cięcia: {-limit:.1f} … {limit:.1f} mm | Widoczne są tylko elementy przecinane przez płaszczyznę.", fill="#555555", font=("Segoe UI",9))
