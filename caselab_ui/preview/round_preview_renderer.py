"""Wydzielony renderer podglądu obudowy okrągłej."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import math

def draw_round_preview(app, params, safe_post_circle_diameter):
    """FIX169: prosty podgląd 2D okrągłej obudowy."""
    c = app.preview_canvas
    c.delete("all")
    app.preview_hitboxes = []
    app._preview_image_refs = []

    def add_round_hitbox(kind, data, bbox, label="", pad=4):
        """FIX170B: klikalny obszar dla trybu okrągłego."""
        try:
            x1, y1, x2, y2 = bbox
            x1, x2 = sorted([float(x1), float(x2)])
            y1, y2 = sorted([float(y1), float(y2)])
            hit_data = dict(data or {})
            try:
                hit_data["_scale"] = scale
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            app.preview_hitboxes.append({
                "kind": kind,
                "data": hit_data,
                "bbox": (x1 - pad, y1 - pad, x2 + pad, y2 + pad),
                "label": label,
            })
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def apply_round_view_offset(name, x, y):
        """FIX170B: przesunięcie widoków okrągłego body/lid w pikselach."""
        try:
            offsets = app.get_preview_view_offsets_config()
            off = offsets.get(name, {})
            return x + float(off.get("dx", 0.0) or 0.0), y + float(off.get("dy", 0.0) or 0.0)
        except Exception:
            return x, y

    def is_round_selected(kind, **data):
        selected = getattr(app, "preview_selected_element", None)
        if not selected or selected.get("kind") != kind:
            return False
        selected_data = selected.get("data", {})
        return all(selected_data.get(k) == v for k, v in data.items())

    try:
        d = float(params.get("round_d", params.get("case_w", 80)))
        wall = float(params.get("round_wall", params.get("wall_front", 2.4)))
        h = float(params.get("case_h", 35))
        bottom = float(params.get("bottom", 2.4))
        lid_th = float(params.get("lid_th", 2.4))
        post_count = int(params.get("round_post_count", 4))
        if post_count not in [3, 4, 6]:
            post_count = 4
        post_circle_d_raw = float(params.get("round_post_circle_d", max(d - 22, 10)))
        post_d = float(params.get("body_post_d", params.get("post_d", 7)))
        clearance = float(params.get("clearance", 0.25))
        safe_post_circle_d = safe_post_circle_diameter(d, wall, post_d, clearance)
        post_circle_clamped = post_circle_d_raw > safe_post_circle_d
        post_circle_d = min(post_circle_d_raw, safe_post_circle_d)
        canvas_w = max(c.winfo_width(), 560)
        canvas_h = max(c.winfo_height(), 560)
        c.create_text(16, 14, text="TRYB OKRĄGŁY / ROUND PREVIEW INTERACTIONS", anchor="nw", font=("Segoe UI", 12, "bold"), fill="#333333")
        c.create_text(16, 38, text="FIX170B: okrągły podgląd ma kliknięcie body/lid i przesuwanie widoków myszą.", anchor="nw", font=("Segoe UI", 8), fill="#666666")
        area_w = canvas_w - 80
        area_h = canvas_h - 120
        scale = min(area_w / max(d * 2.3, 1), area_h / max(d * 1.25, 1))
        scale = max(scale, 1) * app.get_main_preview_zoom_factor()
        pan_x, pan_y = app.get_main_preview_pan()
        cx = canvas_w * 0.36 + pan_x
        cy = canvas_h * 0.52 + pan_y
        cx, cy = apply_round_view_offset("round_body", cx, cy)
        r = d * scale / 2
        inner_r = max(d - 2 * wall, 1) * scale / 2
        c.create_oval(cx-r, cy-r, cx+r, cy+r, outline="#000000", width=3, fill="#f7fbff")
        c.create_oval(cx-inner_r, cy-inner_r, cx+inner_r, cy+inner_r, outline="#777777", width=1, dash=(4,3))
        c.create_text(cx, cy-r-18, text=f"BODY Ø{d:g} mm", font=("Segoe UI", 10, "bold"))
        add_round_hitbox(
            "preview_view",
            {"view": "round_body"},
            (cx-r, cy-r, cx+r, cy+r),
            "okrągła obudowa / body",
            pad=8
        )
        add_round_hitbox(
            "body_area",
            {"view": "round_body"},
            (cx-r*0.92, cy-r*0.92, cx+r*0.92, cy+r*0.92),
            "okrągła obudowa / body",
            pad=0
        )
        if is_round_selected("preview_view", view="round_body") or is_round_selected("body_area", view="round_body"):
            c.create_oval(cx-r-5, cy-r-5, cx+r+5, cy+r+5, outline="#ff7a00", width=2, dash=(6, 3))

        # FIX278W1720F: dla obudowy okrągłej obrys PCB ma być okrągły.
        if bool(params.get("pcb_board_enabled", False)):
            try:
                pcb_x = float(params.get("pcb_board_x", 0) or 0)
                pcb_y = float(params.get("pcb_board_y", 0) or 0)
                pcb_w = max(float(params.get("pcb_board_w", 50) or 50), 0.1)
                pcb_l = max(float(params.get("pcb_board_l", params.get("pcb_board_h", pcb_w)) or pcb_w), 0.1)
                pcb_d = max(0.1, min(pcb_w, pcb_l))
                pcb_z = float(params.get("pcb_board_z", 0) or 0)
                pcb_th = float(params.get("pcb_board_th", 1.6) or 1.6)
                pcb_cx = cx + pcb_x * scale
                pcb_cy = cy - pcb_y * scale
                pr = pcb_d * scale / 2.0
                pcb_bbox = (pcb_cx - pr, pcb_cy - pr, pcb_cx + pr, pcb_cy + pr)
                pcb_selected = is_round_selected("pcb_board", target="pcb_board")
                pcb_locked = bool(params.get("pcb_board_locked", False))
                c.create_oval(*pcb_bbox, outline="", fill="#bbf7d0", width=0, stipple="gray25")
                c.create_oval(
                    *pcb_bbox,
                    outline="#d00000" if pcb_selected else "#15803d",
                    fill="",
                    width=3 if pcb_selected else 2,
                    dash=(6, 3)
                )
                c.create_line(pcb_cx - pr, pcb_cy, pcb_cx + pr, pcb_cy, fill="#16a34a", dash=(3, 3))
                c.create_line(pcb_cx, pcb_cy - pr, pcb_cx, pcb_cy + pr, fill="#16a34a", dash=(3, 3))
                board_hitbox_data = {"target": "pcb_board", "locked": pcb_locked}
                if not pcb_locked:
                    board_hitbox_data["drag_axes"] = [
                        {"field": "pcb_board_x", "dx": 1.0 / scale, "dy": 0.0},
                        {"field": "pcb_board_y", "dx": 0.0, "dy": -1.0 / scale},
                    ]
                add_round_hitbox(
                    "pcb_board",
                    board_hitbox_data,
                    pcb_bbox,
                    "obrys PCB zablokowany" if pcb_locked else "obrys PCB",
                    pad=5,
                )
                c.create_text(
                    pcb_cx,
                    pcb_cy - pr - 6,
                    text=(
                        f"PCB Ø{pcb_d:g}  Z laminatu={pcb_z:g}  laminat={pcb_th:g}"
                        + ("  LOCK" if pcb_locked else "")
                    ),
                    anchor="s",
                    font=("Segoe UI", 7, "bold"),
                    fill="#166534"
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        import math
        # FIX269P: słupki w okrągłym podglądzie muszą respektować
        # główny przełącznik BODY POSTS. Wcześniej rysunek 2D tworzył je
        # bezwarunkowo, mimo że SCAD/STL poprawnie je wyłączał.
        body_posts_preview = params.get("body_posts", True)
        if isinstance(body_posts_preview, str):
            body_posts_preview = body_posts_preview.strip().lower() not in ("0", "false", "off", "nie", "no", "")
        else:
            body_posts_preview = bool(body_posts_preview)

        if body_posts_preview:
            for i in range(post_count):
                ang = math.radians(360/post_count*i + (45 if post_count == 4 else 0))
                px = cx + math.cos(ang) * post_circle_d * scale / 2
                py = cy - math.sin(ang) * post_circle_d * scale / 2
                pr = max(post_d * scale / 2, 3)
                c.create_oval(px-pr, py-pr, px+pr, py+pr, outline="#333333", fill="#fff0c7", width=2)
                c.create_text(px, py, text=str(i+1), font=("Segoe UI", 7, "bold"))
        if body_posts_preview and post_circle_clamped:
            c.create_text(
                16, 58,
                text=f"Uwaga: okrąg słupków był za duży. Ograniczono do Ø{safe_post_circle_d:.1f} mm.",
                anchor="nw",
                font=("Segoe UI", 9, "bold"),
                fill="#b25b00"
            )

        # FIX269N: pozycja LID zależy od rzeczywistych promieni po zoomie.
        # Wcześniej BODY i LID miały stałe środki (36% i 72% szerokości canvasu),
        # więc przy dużym zoomie rosnące okręgi nakładały się na siebie.
        # Zachowujemy stały, czytelny odstęp ekranowy niezależnie od powiększenia.
        lr = (d - 2 * float(params.get("lid_gap", 0.3))) * scale / 2
        round_body_lid_gap_px = 38.0
        lx = cx + r + lr + round_body_lid_gap_px
        ly = cy
        lx, ly = apply_round_view_offset("lid", lx, ly)

        # Nawet zapisany ręczny offset LID nie może spowodować automatycznego
        # nachodzenia na BODY. Przesuwanie całego widoku nadal działa przez Pan.
        min_lid_left = cx + r + round_body_lid_gap_px
        if lx - lr < min_lid_left:
            lx = min_lid_left + lr
        c.create_oval(lx-lr, ly-lr, lx+lr, ly+lr, outline="#0057b8", width=3, fill="#eef5ff")
        c.create_text(lx, ly-lr-18, text=f"LID Ø{d - 2*float(params.get('lid_gap',0.3)):g} mm", font=("Segoe UI", 10, "bold"), fill="#0057b8")
        add_round_hitbox(
            "preview_view",
            {"view": "lid"},
            (lx-lr, ly-lr, lx+lr, ly+lr),
            "okrągła pokrywka / lid",
            pad=8
        )
        add_round_hitbox(
            "lid_area",
            {"view": "lid"},
            (lx-lr*0.92, ly-lr*0.92, lx+lr*0.92, ly+lr*0.92),
            "okrągła pokrywka / lid",
            pad=0
        )
        if is_round_selected("preview_view", view="lid") or is_round_selected("lid_area", view="lid"):
            c.create_oval(lx-lr-5, ly-lr-5, lx+lr+5, ly+lr+5, outline="#ff7a00", width=2, dash=(6, 3))

        # FIX270: otwory i napisy są widoczne również w podglądzie okrągłym.
        holes = [i for i in (params.get("holes", []) or []) if isinstance(i, dict) and i.get("enabled", True) is not False]
        texts = [i for i in (params.get("texts", params.get("text_items", [])) or []) if isinstance(i, dict) and i.get("enabled", True) is not False]

        def draw_round_shape(px, py, item, outline="#b00020", fill=""):
            try:
                w = max(float(item.get("w", 4) or 4) * scale, 3)
                hh = max(float(item.get("h", item.get("w", 4)) or 4) * scale, 3)
                typ = str(item.get("type", "rect") or "rect").lower()
                if typ == "circle":
                    rr = w / 2
                    c.create_oval(px-rr, py-rr, px+rr, py+rr, outline=outline, width=2, fill=fill)
                elif typ in ["oval", "slot", "rounded"]:
                    c.create_oval(px-w/2, py-hh/2, px+w/2, py+hh/2, outline=outline, width=2, fill=fill)
                else:
                    c.create_rectangle(px-w/2, py-hh/2, px+w/2, py+hh/2, outline=outline, width=2, fill=fill)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # Otwory LID: rzut z góry na niebieskiej pokrywce.
        for idx, item in enumerate(holes):
            wall_name = str(item.get("wall", "") or "").lower()
            if wall_name not in ["lid", "lid_inside"]:
                continue
            px = lx + float(item.get("x", 0) or 0) * scale
            py = ly - float(item.get("y", 0) or 0) * scale
            mode = str(item.get("feature_mode", "cut") or "cut").lower()
            color = "#b00020" if mode in ["cut", "otwór na wylot", "otwor na wylot"] else ("#a65a00" if "recess" in mode or "wgł" in mode else "#0f7b3e")
            draw_round_shape(px, py, item, outline=color)
            add_round_hitbox("hole", {"index": idx}, (px-6, py-6, px+6, py+6), str(item.get("name", "otwór LID")), pad=4)

        # Napisy LID: pozycja i orientacja na pokrywce.
        for idx, item in enumerate(texts):
            wall_name = str(item.get("wall", "") or "").lower()
            if wall_name not in ["lid", "lid_inside"]:
                continue
            px = lx + float(item.get("x", 0) or 0) * scale
            py = ly - float(item.get("y", 0) or 0) * scale
            label = str(item.get("text", "") or "")
            if label:
                c.create_text(px, py, text=label, font=("Segoe UI", max(7, min(16, int(float(item.get("size", 6) or 6)*scale*0.45))), "bold"), fill="#6a1b9a")
                add_round_hitbox("text", {"index": idx}, (px-20, py-10, px+20, py+10), label, pad=3)

        # Otwory i napisy boczne: znaczniki na obwodzie BODY.
        side_anchor = {
            "front": (cx, cy+r),
            "back": (cx, cy-r),
            "left": (cx-r, cy),
            "right": (cx+r, cy),
        }
        side_offset = {"front": (0, 14), "back": (0, -14), "left": (-14, 0), "right": (14, 0)}
        for idx, item in enumerate(holes):
            wall_name = str(item.get("wall", "") or "").lower()
            if wall_name not in side_anchor:
                continue
            ax, ay = side_anchor[wall_name]; ox, oy = side_offset[wall_name]
            pos = float(item.get("x", 0) or 0) if wall_name in ["front", "back"] else float(item.get("y", 0) or 0)
            if wall_name in ["front", "back"]:
                px, py = ax + pos*scale, ay + oy
            else:
                px, py = ax + ox, ay - pos*scale
            draw_round_shape(px, py, item, outline="#b00020", fill="#fff4f4")
            c.create_text(px, py+10, text=str(item.get("name", "otwór")), font=("Segoe UI", 7), fill="#7a0015")
            add_round_hitbox("hole", {"index": idx}, (px-8, py-8, px+8, py+8), str(item.get("name", "otwór boczny")), pad=4)

        for idx, item in enumerate(texts):
            wall_name = str(item.get("wall", "") or "").lower()
            if wall_name not in side_anchor:
                continue
            ax, ay = side_anchor[wall_name]; ox, oy = side_offset[wall_name]
            pos = float(item.get("x", 0) or 0) if wall_name in ["front", "back"] else float(item.get("y", 0) or 0)
            if wall_name in ["front", "back"]:
                px, py = ax + pos*scale, ay + oy*2.2
            else:
                px, py = ax + ox*2.2, ay - pos*scale
            label = str(item.get("text", "") or "")
            if label:
                c.create_text(px, py, text=label, font=("Segoe UI", 8, "bold"), fill="#6a1b9a")
                add_round_hitbox("text", {"index": idx}, (px-18, py-8, px+18, py+8), label, pad=3)

        two_halves = "2 połówki" in str(params.get("shell_construction_mode", "")).lower() or "2 polowki" in str(params.get("shell_construction_mode", "")).lower()
        if two_halves:
            split_z = float(params.get("shell_split_z", h/2) or h/2)
            c.create_text(16, 58, text=f"TRYB 2 POŁÓWKI OKRĄGŁE — podział Z={split_z:g} mm", anchor="nw", font=("Segoe UI", 9, "bold"), fill="#b25b00")
            thread_preview = params.get("round_thread_enabled", False)
            if isinstance(thread_preview, str):
                thread_preview = thread_preview.strip().lower() not in ("0", "false", "off", "nie", "no", "")
            else:
                thread_preview = bool(thread_preview)
            if thread_preview:
                thread_depth = max(float(params.get("round_thread_depth", 0.8) or 0.8), 0.0)
                thread_clear = max(float(params.get("round_thread_clearance", 0.35) or 0.35), 0.0)
                thread_h = max(float(params.get("round_thread_h", 6.0) or 6.0), 0.0)
                thread_pitch = max(float(params.get("round_thread_pitch", 4.0) or 4.0), 0.1)
                thread_starts = max(1, int(round(float(params.get("round_thread_starts", 1) or 1))))
                round_inner_d = max(d - 2.0 * wall, 1.0)
                male_core_d = max(round_inner_d - 2.0 * (thread_depth + thread_clear), 1.0)
                male_outer_d = male_core_d + 2.0 * thread_depth
                female_outer_d = male_outer_d + 2.0 * thread_clear
                mr = male_outer_d * scale / 2.0
                fr = female_outer_d * scale / 2.0
                c.create_oval(cx-mr, cy-mr, cx+mr, cy+mr, outline="#ff7a00", width=2, dash=(5, 3))
                c.create_oval(lx-fr, ly-fr, lx+fr, ly+fr, outline="#ff7a00", width=2, dash=(5, 3))
                c.create_text(
                    16, 78,
                    text=(
                        f"GWINT ON: H={thread_h:g} mm, skok={thread_pitch:g} mm, "
                        f"rdzeń Ø{male_core_d:g}, grzbiet Ø{male_outer_d:g}, rowek Ø{female_outer_d:g}, zaczepy={thread_starts}"
                    ),
                    anchor="nw",
                    font=("Segoe UI", 9, "bold"),
                    fill="#c05a00"
                )

        info = [
            f"Średnica zewnętrzna: {d:g} mm",
            f"Średnica wewnętrzna: {max(d-2*wall, 1):g} mm",
            f"Wysokość body: {h:g} mm",
            f"Dno: {bottom:g} mm",
            f"Pokrywka: {lid_th:g} mm",
            f"Słupki: {post_count} szt. na Ø{post_circle_d:g} mm",
        ]
        c.create_text(16, canvas_h-42, text="Kliknij body lub lid, żeby przełączyć zakładkę. Przytrzymaj i przeciągnij widok, żeby przesunąć rysunek.", anchor="sw", font=("Segoe UI", 8), fill="#666666")
        c.create_text(16, canvas_h-22, text="  |  ".join(info), anchor="sw", font=("Segoe UI", 8), fill="#444444")
        app.draw_body_space_overlay(params, canvas_w, canvas_h)
    except Exception as e:
        c.create_text(12, 12, text=f"Błąd podglądu okrągłego: {e}", anchor="nw", fill="#a00000")
