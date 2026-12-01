"""R3.5 — wydzielony generator otworów OpenSCAD.

Moduł zachowuje bitowo kontrakt legacy ``holes_to_scad`` wydzielony z
``scad_generation.py``. Dalsza dekompozycja helperów może być wykonywana
niezależnie, pod ochroną testów kontraktowych R3.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import math

from caselab_core.compound_preset_tools import vertical_corner_wrap_plan
from caselab_geometry.hole_shapes import ALL_HOLE_SHAPES


def holes_to_scad(holes, params=None):
    """Zamienia listę elementów z GUI na fragmenty kodu OpenSCAD.

    FIX90:
    Element może działać jako:
    - cut / otwór na wylot,
    - recess / wgłębienie bez przebicia ściany,
    - raised / element wypukły.
    """
    params = params or {}
    body_lines = []
    body_final_cut_lines = []
    lid_lines = []
    body_raised_lines = []
    lid_raised_lines = []
    front_panel_lines = []
    back_panel_lines = []
    front_panel_raised_lines = []
    back_panel_raised_lines = []
    panel_seam_hole_cut_lines = []  # FIX271K
    # W1746A6: końcowe ponowne wycięcia otworów na wylot panelu scalonego.
    # body() dodaje po pierwszym difference() kolejne dodatnie bryły (słupki,
    # prowadnice, uchwyty PCB itd.). Jeżeli któraś z nich wejdzie w światło
    # otworu FRONT/BACK, w Mini3D widać ją jako małą „kropkę”. Dlatego otwór
    # panelu scalonego musi być ponownie wybity na samym końcu stosu BODY.
    integrated_panel_final_cut_lines = []

    # W1745O2/A45: tapeta całej ściany może zawierać setki modułów.
    # A45 nie zapisuje już setek powtarzających się translate()+shape do SCAD.
    # W obrębie ściany/trybu/głębokości grupujemy identyczną geometrię 2D i
    # przekazujemy do OpenSCAD tylko tablicę [x,y,angle] + jedną pętlę for().
    # Klucz nadrzędny: (wall, feature_mode, depth), podklucz: (shape,w,h,radius).
    wallpaper_2d_batches = {}
    # A41E/A45: prawdziwe główki nitów są grupowane osobno. A45 generuje jedną
    # bryłę profilu rotate_extrude() i powiela ją pętlą for() po współrzędnych.
    wallpaper_rivet_batches = {}

    allowed_shapes = ALL_HOLE_SHAPES

    def hole_intersects_panel_area(side, x, z, w, h, angle=0.0):
        """Czy otwór/preset należy do obszaru panelu front/back.

        FIX139:
        Gdy preset jest zbyt nisko albo przy krawędzi panelu, wcześniejszy generator
        potrafił wyciąć jednocześnie panel i kawałek obudowy/ramki.
        Jeśli otwór przecina obszar panelu i kopiowanie otworów do panelu jest włączone,
        traktujemy go jako otwór panelowy: trafia do panelu, ale nie robi dodatkowego
        wycięcia w obudowie.
        """
        try:
            if side == "front":
                if not params.get("front_panel_enabled", False) or not params.get("front_panel_copy_holes", True):
                    return False
                px = float(params.get("front_panel_x", 0))
                pz = float(params.get("front_panel_z", 0))
                pw = float(params.get("front_panel_w", 0))
                ph = float(params.get("front_panel_h", 0))
            elif side == "back":
                if not params.get("back_panel_enabled", False) or not params.get("back_panel_copy_holes", True):
                    return False
                px = float(params.get("back_panel_x", 0))
                pz = float(params.get("back_panel_z", 0))
                pw = float(params.get("back_panel_w", 0))
                ph = float(params.get("back_panel_h", 0))
            else:
                return False

            clearance = float(params.get("panel_clearance", 0))
            margin = max(clearance, 0.0) + 0.05

            # W1745K: dla obróconego prostokąta/szczeliny bierzemy obwiednię
            # po obrocie, aby element przy krawędzi panelu nie został błędnie
            # zakwalifikowany jako całkowicie poza panelem.
            import math
            a = math.radians(float(angle or 0.0))
            c, sn = abs(math.cos(a)), abs(math.sin(a))
            half_x = (float(w) * c + float(h) * sn) / 2.0
            half_z = (float(w) * sn + float(h) * c) / 2.0
            hx1 = float(x) - half_x
            hx2 = float(x) + half_x
            hz1 = float(z) - half_z
            hz2 = float(z) + half_z

            px1 = px - pw / 2 - margin
            px2 = px + pw / 2 + margin
            pz1 = pz - ph / 2 - margin
            pz2 = pz + ph / 2 + margin

            return hx2 >= px1 and hx1 <= px2 and hz2 >= pz1 and hz1 <= pz2
        except Exception:
            return False

    # W1746A5: po scaleniu panelu z BODY element wypukły nie może istnieć
    # "w środku" otworu na wylot. Dla osobnego panelu podobny detal mógł mieć
    # sens jako część dodatkowego uchwytu, ale po scaleniu jego stopa nie ma już
    # materiału, do którego mogłaby być przyklejona. W praktyce taki osierocony
    # słupek/kołek był widoczny od zewnątrz jako pojedyncza kropka w oknie.
    # Usuwamy wyłącznie element wypukły, którego CAŁY obrys stopy mieści się
    # wewnątrz jednego otworu CUT tego samego scalonego panelu. Częściowe
    # nakładanie nie jest usuwane, więc słupki przy krawędziach okien zostają.
    def _feature_mode_value(item):
        raw = str(item.get("feature_mode", item.get("mode", "cut")) or "cut").strip().lower()
        return {
            "otwór na wylot": "cut", "otwor na wylot": "cut", "hole": "cut",
            "wycięcie": "cut", "wyciecie": "cut", "wycinany na wylot": "cut",
            "wgłębienie / kieszeń": "recess", "wglebienie / kieszen": "recess",
            "wgłębienie": "recess", "wglebienie": "recess", "pocket": "recess",
            "element wypukły": "raised", "wypukły": "raised", "wypukly": "raised",
            "add": "raised", "boss": "raised",
        }.get(raw, raw)

    def _panel_side_for_wall(wall):
        wall = str(wall or "").strip().lower().replace("-", "_").replace(" ", "_")
        if wall in {"front", "panel_front"}:
            return "front"
        if wall in {"back", "panel_back"}:
            return "back"
        return None

    def _integrated_side(side):
        return side in {"front", "back"} and str(params.get(f"{side}_panel_mount", "") or "").strip().lower() == "scalony — udawany panel w ścianie"

    def _cut_belongs_to_integrated_panel(item, side):
        if not _integrated_side(side) or _feature_mode_value(item) != "cut":
            return False
        wall = str(item.get("wall") or item.get("side") or item.get("target") or "").strip().lower().replace("-", "_").replace(" ", "_")
        if wall == f"panel_{side}":
            return True
        if wall != side:
            return False
        try:
            x = float(item.get("x", 0.0)); z = float(item.get("z", 0.0))
            w = float(item.get("w", 0.0)); h = float(item.get("h", 0.0))
            a = float(item.get("rotate", item.get("rotation", 0.0)) or 0.0)
        except Exception:
            return False
        return hole_intersects_panel_area(side, x, z, w, h, a)

    def _item_enabled_for_orphan_cleanup(item):
        value = item.get("enabled", True)
        if isinstance(value, str):
            return value.strip().lower() not in {"0", "false", "nie", "no", "off", ""}
        return bool(value)

    integrated_panel_cuts = {"front": [], "back": []}
    for _cut in holes:
        if not isinstance(_cut, dict) or not _item_enabled_for_orphan_cleanup(_cut):
            continue
        _side = _panel_side_for_wall(_cut.get("wall") or _cut.get("side") or _cut.get("target"))
        if _side and _cut_belongs_to_integrated_panel(_cut, _side):
            integrated_panel_cuts[_side].append(dict(_cut))

    def _rotate_local_to_world(cx, cz, u, v, angle_deg):
        import math
        a = math.radians(float(angle_deg or 0.0))
        ca, sa = math.cos(a), math.sin(a)
        return cx + u * ca - v * sa, cz + u * sa + v * ca

    def _feature_outline_samples(x, z, w, h, shape, angle_deg):
        """Punkty na rzeczywistym obrysie stopy; używane tylko do bezpiecznego full-containment."""
        import math
        w = max(float(w), 0.001); h = max(float(h), 0.001)
        hw, hh = w / 2.0, h / 2.0
        shape = str(shape or "rect").strip().lower()
        pts = [(0.0, 0.0)]
        if shape in {"circle", "oval"}:
            for i in range(24):
                a = 2.0 * math.pi * i / 24.0
                pts.append((hw * math.cos(a), hh * math.sin(a)))
        elif shape == "slot":
            # Obrys kapsuły zgodny z slot_2d().
            r = min(hw, hh)
            if w >= h:
                c = max(hw - r, 0.0)
                for sign in (-1.0, 1.0):
                    cx = sign * c
                    for i in range(12):
                        a = 2.0 * math.pi * i / 12.0
                        pts.append((cx + r * math.cos(a), r * math.sin(a)))
            else:
                c = max(hh - r, 0.0)
                for sign in (-1.0, 1.0):
                    cz0 = sign * c
                    for i in range(12):
                        a = 2.0 * math.pi * i / 12.0
                        pts.append((r * math.cos(a), cz0 + r * math.sin(a)))
        elif shape == "diamond":
            pts += [(0, hh), (hw, 0), (0, -hh), (-hw, 0)]
        elif shape in {"hex", "hexagon"}:
            pts += [(0, hh), (hw, hh/2), (hw, -hh/2), (0, -hh), (-hw, -hh/2), (-hw, hh/2)]
        else:
            # Dla rect/rounded i kształtów specjalnych używamy obwiedni.
            # Jest to konserwatywne: może pozostawić detal, ale nie usunie go
            # błędnie przy nieregularnym wycięciu.
            pts += [(-hw,-hh), (-hw,hh), (hw,-hh), (hw,hh), (0,-hh), (0,hh), (-hw,0), (hw,0)]
        return [_rotate_local_to_world(float(x), float(z), u, v, angle_deg) for u, v in pts]

    def _point_inside_cut(cut, px, pz, inset=0.04):
        """Czy punkt jest wewnątrz prostego profilu CUT z małym marginesem do krawędzi."""
        import math
        try:
            cx = float(cut.get("x", 0.0)); cz = float(cut.get("z", 0.0))
            w = max(float(cut.get("w", 0.0)), 0.001); h = max(float(cut.get("h", 0.0)), 0.001)
            angle = math.radians(float(cut.get("rotate", cut.get("rotation", 0.0)) or 0.0))
            shape = str(cut.get("type", "rect") or "rect").strip().lower()
            radius = max(float(cut.get("radius", 0.0) or 0.0), 0.0)
        except Exception:
            return False
        dx, dz = float(px) - cx, float(pz) - cz
        ca, sa = math.cos(angle), math.sin(angle)
        # odwrotny obrót do lokalnego układu otworu
        u = dx * ca + dz * sa
        v = -dx * sa + dz * ca
        hw = max(w / 2.0 - inset, 0.001)
        hh = max(h / 2.0 - inset, 0.001)
        au, av = abs(u), abs(v)
        if shape == "circle":
            rr = max(min(w, h) / 2.0 - inset, 0.001)
            return u*u + v*v <= rr*rr
        if shape == "oval":
            return (u / hw) ** 2 + (v / hh) ** 2 <= 1.0
        if shape == "slot":
            r = max(min(w, h) / 2.0 - inset, 0.001)
            if w >= h:
                c = max(w / 2.0 - min(w, h) / 2.0, 0.0)
                qx = max(au - c, 0.0)
                return qx*qx + v*v <= r*r
            c = max(h / 2.0 - min(w, h) / 2.0, 0.0)
            qz = max(av - c, 0.0)
            return u*u + qz*qz <= r*r
        if shape == "diamond":
            return au / hw + av / hh <= 1.0
        if shape in {"hex", "hexagon"}:
            # Symetryczny sześciokąt z hole_shape_2d().
            if au > hw or av > hh:
                return False
            return av <= hh - (hh / 2.0) * (au / hw)
        if shape == "rounded":
            rr = min(max(radius - inset, 0.0), hw, hh)
            if rr <= 0.0:
                return au <= hw and av <= hh
            qx = max(au - (hw - rr), 0.0)
            qz = max(av - (hh - rr), 0.0)
            return qx*qx + qz*qz <= rr*rr
        if shape == "rect":
            return au <= hw and av <= hh
        # Dla profili specjalnych nie zgadujemy ich wnętrza. Pełne bbox z
        # marginesem jest wystarczające tylko jako bardzo konserwatywny przypadek.
        return au <= hw and av <= hh

    def _orphan_raised_in_integrated_cut(side, x, z, w, h, shape, angle_deg):
        if not _integrated_side(side):
            return False
        samples = _feature_outline_samples(x, z, w, h, shape, angle_deg)
        for cut in integrated_panel_cuts.get(side, ()): 
            if all(_point_inside_cut(cut, px, pz) for px, pz in samples):
                return True
        return False

    def scad_angle_suffix(value):
        """Zachowuje stary tekst SCAD dla 0°, a dla obrotu dopisuje opcjonalny argument."""
        try:
            value = float(value)
        except Exception:
            value = 0.0
        return f", {value}" if abs(value) >= 1e-9 else ""

    def wallpaper_batch_add(wall, feature_mode, depth, a, b, w, h, hole_type, radius, angle, flat_clip=False):
        """A45: grupuj identyczne moduły 2D i zapisuj tylko pozycję/obrót."""
        depth_key = 0.0 if feature_mode == "cut" else round(float(depth), 6)
        batch_key = (str(wall), str(feature_mode), depth_key, bool(flat_clip))
        geom_key = (
            str(hole_type), round(float(w), 6), round(float(h), 6),
            round(float(radius), 6),
        )
        groups = wallpaper_2d_batches.setdefault(batch_key, {})
        groups.setdefault(geom_key, []).append((float(a), float(b), float(angle or 0.0)))

    def wallpaper_rivet_batch_add(wall, profile, total_h, head_h, a, b, diameter):
        """A45: zbierz nity 3D o wspólnej średnicy/profilu w jedną pętlę."""
        profile = str(profile or "FLAT").strip().upper()
        total_h = max(float(total_h), 0.01)
        head_h = max(min(float(head_h), total_h), 0.0)
        diameter = max(float(diameter), 0.1)
        key = (str(wall), profile, round(total_h, 6), round(head_h, 6), round(diameter, 6))
        wallpaper_rivet_batches.setdefault(key, []).append((float(a), float(b)))

    @staticmethod
    def _a45_scad_number(value):
        value = float(value)
        if abs(value) < 5e-8:
            value = 0.0
        text = f"{value:.6f}".rstrip("0").rstrip(".")
        return text if text not in {"-0", ""} else "0"

    def _a45_scad_points(rows):
        return "[" + ",".join(
            "[" + ",".join(_a45_scad_number(v) for v in row) + "]" for row in rows
        ) + "]"

    def wallpaper_rivet_primitive_scad(profile, total_h, head_h, diameter):
        """A45: jedna ciągła bryła obrotowa główki zamiast 3-4 cylinder() w union()."""
        r = max(float(diameter) / 2.0, 0.05)
        total_h = max(float(total_h), 0.01)
        head_h = max(min(float(head_h), total_h), 0.0)
        profile = str(profile or "FLAT").strip().upper()
        base_h = max(total_h - head_h, 0.0)
        # 16 boków przy standardowych nitach FDM daje znacznie mniejszy mesh,
        # a kopuła nadal jest optycznie okrągła. Większe łby dostają 18 boków.
        fn = 20 if diameter >= 3.2 else (18 if diameter >= 2.2 else 16)
        embed = min(0.06, max(total_h * 0.10, 0.025))
        pts = [(0.0, -embed), (r, -embed)]
        if profile == "COUNTERSUNK":
            if base_h > 0.005:
                pts.append((r, base_h))
            pts.extend([(r * 0.52, total_h), (0.0, total_h)])
        elif profile == "DOME":
            z0 = base_h
            if base_h > 0.005:
                pts.append((r, z0))
            hh = max(head_h, 0.01)
            pts.extend([
                (r * 0.96, z0 + hh * 0.32),
                (r * 0.72, z0 + hh * 0.68),
                (r * 0.18, total_h),
                (0.0, total_h),
            ])
        else:  # FLAT/fallback
            pts.extend([(r, total_h), (0.0, total_h)])
        ptxt = _a45_scad_points(pts)
        return f"rotate_extrude(convexity=4, $fn={fn}) polygon(points={ptxt});"

    def wallpaper_rivet_local_scad(profile, total_h, head_h, diameter, positions):
        """A45: jedna pętla for() + jeden profil rotate_extrude() dla całej grupy."""
        primitive = wallpaper_rivet_primitive_scad(profile, total_h, head_h, diameter)
        if not positions:
            return "// A45: brak nitów"
        pts = _a45_scad_points(positions)
        return f"for (p = {pts}) translate([p[0], p[1], 0]) {primitive}"

    def wallpaper_rivet_batch_scad(wall, profile, total_h, head_h, diameter, positions):
        local = wallpaper_rivet_local_scad(profile, total_h, head_h, diameter, positions)
        label = (f"// A45: proceduralne nity 3D {wall.upper()} / {profile} / "
                 f"Ø{diameter:g} / {len(positions)} szt. / 1 for-loop")
        # Zachowujemy identyfikator A41E dla zgodności starych diagnostyk/testów.
        legacy = f"// A41E: nity 3D {wall.upper()} / {profile} / Ø{diameter:g} / {len(positions)} szt."
        if wall == "lid":
            return f"{legacy}\n{label}\n        translate([0, 0, lid_th])\n            {local}"
        if wall == "bottom":
            return f"{legacy}\n{label}\n    mirror([0,0,1])\n        {local}"
        if wall == "front":
            return f"{legacy}\n{label}\n    translate([0, -case_l/2, 0]) rotate([90,0,0])\n        {local}"
        if wall == "back":
            return f"{legacy}\n{label}\n    translate([0, case_l/2, 0]) mirror([0,1,0]) rotate([90,0,0])\n        {local}"
        if wall == "right":
            return f"{legacy}\n{label}\n    translate([case_w/2, 0, 0]) rotate([90,0,90])\n        {local}"
        if wall == "left":
            return f"{legacy}\n{label}\n    translate([-case_w/2, 0, 0]) mirror([1,0,0]) rotate([90,0,90])\n        {local}"
        raise ValueError(f"Nieobsługiwana ściana nitu A45: {wall}")

    def wallpaper_profile_scad(groups, wall=None, flat_clip=False):
        """A45: identyczne kształty 2D są jedną instrukcją for(), nie N translate().

        Dla RIVETED na pionowych płaskich ścianach dodajemy 0.10 mm technicznego
        odsunięcia od styku z rounded corner. Dokładne stykanie 2D profilu z
        krzywizną BODY powodowało bardzo kosztowne przypadki CGAL na LEFT/RIGHT.
        """
        lines = []
        for (shape, w, h, radius), rows in groups.items():
            pts = _a45_scad_points(rows)
            lines.append(
                f'for (p = {pts}) translate([p[0], p[1]]) '
                f'oriented_hole_shape_2d("{shape}", {w:g}, {h:g}, {radius:g}, p[2]);'
            )
        payload = "\n                        ".join(lines)
        union_code = "union() {\n                        " + payload + "\n                    }"
        if flat_clip and wall in {"front", "back", "left", "right"}:
            span = "case_w" if wall in {"front", "back"} else "case_l"
            return (
                "intersection() {\n"
                f"                    {union_code}\n"
                f"                    translate([0, case_h/2]) square([max({span} - 2*corner_r - 0.20, 0.10), case_h + 0.40], center=true);\n"
                "                }"
            )
        return union_code

    def wallpaper_batch_scad(wall, feature_mode, depth, groups, flat_clip=False):
        """A45: jedna bryła 3D z proceduralnie skompresowanego profilu tapety."""
        profile = wallpaper_profile_scad(groups, wall=wall, flat_clip=flat_clip)
        count = sum(len(rows) for rows in groups.values())
        group_count = len(groups)
        label = (f"// W1745O2: tapeta zbiorcza {wall.upper()} / {feature_mode} / {count} modułów\n"
                 f"// A45: profil proceduralny / {group_count} grup geometrii / {count} instancji")
        d = max(float(depth), 0.01)

        if wall == "lid":
            if feature_mode == "cut":
                return (
                    f"{label}\n"
                    "        translate([0, 0, -0.6])\n"
                    "            linear_extrude(height = max(lid_th, shell_upper_top_th) + 1.2)\n"
                    f"                {profile}"
                )
            if feature_mode == "recess":
                d_expr = f"min(max({d}, 0.01), max(lid_th - 0.05, 0.01))"
                return (
                    f"{label}\n"
                    f"        translate([0, 0, lid_th - {d_expr} - 0.01])\n"
                    f"            linear_extrude(height = {d_expr} + 0.04)\n"
                    f"                {profile}"
                )
            return (
                f"{label}\n"
                "        translate([0, 0, lid_th])\n"
                f"            linear_extrude(height = max({d}, 0.01))\n"
                f"                {profile}"
            )

        if wall == "bottom":
            if feature_mode == "cut":
                normal = (
                    f"{label}\n"
                    "        translate([0, 0, -0.1])\n"
                    "            linear_extrude(height = bottom + 0.3)\n"
                    f"                {profile}"
                )
                final = (
                    f"{label} / finalny przelot przez dodatki BODY\n"
                    "        translate([0, 0, -0.2])\n"
                    "            linear_extrude(height = case_h + 0.4)\n"
                    f"                {profile}"
                )
                return normal, final
            if feature_mode == "recess":
                d_expr = f"min(max({d}, 0.01), max(bottom - 0.05, 0.01))"
                return (
                    f"{label}\n"
                    "        translate([0, 0, -0.01])\n"
                    f"            linear_extrude(height = {d_expr} + 0.04)\n"
                    f"                {profile}"
                )
            return (
                f"{label}\n"
                f"    translate([0, 0, -max({d}, 0.01)])\n"
                f"        linear_extrude(height = max({d}, 0.01))\n"
                f"            {profile}"
            )

        if wall in {"front", "back"}:
            is_back = wall == "back"
            active = "wall_back" if is_back else "wall_front"
            if feature_mode == "cut":
                y_center = f"case_l / 2 - {active} / 2" if is_back else f"-case_l / 2 + {active} / 2"
                return (
                    f"{label}\n"
                    f"        translate([0, {y_center}, 0])\n"
                    "            rotate([90, 0, 0])\n"
                    f"                linear_extrude(height = {active} + 1.2, center = true)\n"
                    f"                    {profile}"
                )
            if feature_mode == "recess":
                d_expr = f"min(max({d}, 0.01), max({active} - 0.05, 0.01))"
                y_center = f"case_l / 2 - {d_expr} / 2 + 0.01" if is_back else f"-case_l / 2 + {d_expr} / 2 - 0.01"
                return (
                    f"{label}\n"
                    f"        translate([0, {y_center}, 0])\n"
                    "            rotate([90, 0, 0])\n"
                    f"                linear_extrude(height = {d_expr} + 0.04, center = true)\n"
                    f"                    {profile}"
                )
            y_center = f"case_l / 2 + max({d}, 0.01) / 2" if is_back else f"-case_l / 2 - max({d}, 0.01) / 2"
            return (
                f"{label}\n"
                f"    translate([0, {y_center}, 0])\n"
                "        rotate([90, 0, 0])\n"
                f"            linear_extrude(height = max({d}, 0.01), center = true)\n"
                f"                {profile}"
            )

        if wall in {"left", "right"}:
            is_right = wall == "right"
            active = "wall_right" if is_right else "wall_left"
            if feature_mode == "cut":
                x_center = f"case_w / 2 - {active} / 2" if is_right else f"-case_w / 2 + {active} / 2"
                return (
                    f"{label}\n"
                    f"        translate([{x_center}, 0, 0])\n"
                    "            rotate([90, 0, 90])\n"
                    f"                linear_extrude(height = {active} + 1.2, center = true)\n"
                    f"                    {profile}"
                )
            if feature_mode == "recess":
                d_expr = f"min(max({d}, 0.01), max({active} - 0.05, 0.01))"
                x_center = f"case_w / 2 - {d_expr} / 2 + 0.01" if is_right else f"-case_w / 2 + {d_expr} / 2 - 0.01"
                return (
                    f"{label}\n"
                    f"        translate([{x_center}, 0, 0])\n"
                    "            rotate([90, 0, 90])\n"
                    f"                linear_extrude(height = {d_expr} + 0.04, center = true)\n"
                    f"                    {profile}"
                )
            x_center = f"case_w / 2 + max({d}, 0.01) / 2" if is_right else f"-case_w / 2 - max({d}, 0.01) / 2"
            return (
                f"{label}\n"
                f"    translate([{x_center}, 0, 0])\n"
                "        rotate([90, 0, 90])\n"
                f"            linear_extrude(height = max({d}, 0.01), center = true)\n"
                f"                {profile}"
            )

        raise ValueError(f"Nieobsługiwana ściana tapety SCAD: {wall}")

    def append_panel_feature(side, x, z, w, h, hole_type, radius, feature_mode, depth, comment, panel_inside=False, angle=0.0, semantic_role=""):
        """Dodaje element do panelu albo — W1746A — bezpośrednio do ściany, jeśli panel jest scalony."""
        try:
            integrated = str(params.get(f"{side}_panel_mount", "")).strip().lower() == "scalony — udawany panel w ścianie"
            if integrated and side in {"front", "back"}:
                is_back_txt = "true" if side == "back" else "false"
                # W1746A2: po scaleniu panelu z BODY zachowujemy stronę elementu.
                # Otwór na wylot jest wspólny dla obu powierzchni, ale wgłębienia
                # i wypukłości oznaczone jako panel_feature_side=inside (oraz
                # elementy grup switch/PCB automatycznie traktowane jako inside)
                # muszą pozostać po WEWNĘTRZNEJ stronie ściany. W A1 były
                # błędnie przenoszone na zewnętrzne lico „udawanego panelu”.
                if feature_mode == "cut":
                    body_lines.append(
                        f'{comment} / panel scalony\n        shaped_hole_front_back({x}, {z}, {w}, {h}, "{hole_type}", {radius}, {is_back_txt}{scad_angle_suffix(angle)});'
                    )
                    # W1746A6: ponawiamy ten sam przelot po wszystkich dodatnich
                    # bryłach BODY. Głębszy cutter usuwa też materiał tuż za
                    # wewnętrznym licem ściany, jeżeli wchodzi w światło otworu.
                    integrated_panel_final_cut_lines.append(
                        f'{comment} / panel scalony / finalny przelot\n        integrated_panel_final_hole_front_back({x}, {z}, {w}, {h}, "{hole_type}", {radius}, {is_back_txt}{scad_angle_suffix(angle)});'
                    )
                elif feature_mode == "recess":
                    if panel_inside and semantic_role == "round_switch_body_recess":
                        recess_module = "shaped_recess_front_back_inside_preserve_outer_skin"
                    else:
                        recess_module = "shaped_recess_front_back_inside" if panel_inside else "shaped_recess_front_back"
                    body_lines.append(
                        f'{comment} / panel scalony{(" / inside" if panel_inside else "")}\n        {recess_module}({x}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, {is_back_txt}{scad_angle_suffix(angle)});'
                    )
                else:
                    raised_module = "shaped_raised_front_back_inside" if panel_inside else "shaped_raised_front_back"
                    body_raised_lines.append(
                        f'{comment} / panel scalony{(" / inside" if panel_inside else "")}\n    {raised_module}({x}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, {is_back_txt}{scad_angle_suffix(angle)});'
                    )
                return True

            if side == "front":
                px = x - float(params.get("front_panel_x", 0))
                pz = z - float(params.get("front_panel_z", 0))
                # Front: zewnętrzna strona to -Y, inside to +Y.
                positive_side = bool(panel_inside)
                is_back_txt = "true" if positive_side else "false"
                if feature_mode == "cut":
                    front_panel_lines.append(
                        f'{comment}\n            panel_hole_cut({px}, {pz}, {w}, {h}, "{hole_type}", {radius}{scad_angle_suffix(angle)});'
                    )
                elif feature_mode == "recess":
                    recess_module = "panel_recess_cut_preserve_opposite_skin" if semantic_role == "round_switch_body_recess" else "panel_recess_cut"
                    front_panel_lines.append(
                        f'{comment}\n            {recess_module}({px}, {pz}, {w}, {h}, "{hole_type}", {radius}, {depth}, {is_back_txt}{scad_angle_suffix(angle)});'
                    )
                else:
                    front_panel_raised_lines.append(
                        f'{comment}\n        panel_raised_feature({px}, {pz}, {w}, {h}, "{hole_type}", {radius}, {depth}, {is_back_txt}{scad_angle_suffix(angle)});'
                    )
                return True

            if side == "back":
                px = x - float(params.get("back_panel_x", 0))
                pz = z - float(params.get("back_panel_z", 0))
                # Back: zewnętrzna strona to +Y, inside to -Y.
                positive_side = not bool(panel_inside)
                is_back_txt = "true" if positive_side else "false"
                if feature_mode == "cut":
                    back_panel_lines.append(
                        f'{comment}\n            panel_hole_cut({px}, {pz}, {w}, {h}, "{hole_type}", {radius}{scad_angle_suffix(angle)});'
                    )
                elif feature_mode == "recess":
                    recess_module = "panel_recess_cut_preserve_opposite_skin" if semantic_role == "round_switch_body_recess" else "panel_recess_cut"
                    back_panel_lines.append(
                        f'{comment}\n            {recess_module}({px}, {pz}, {w}, {h}, "{hole_type}", {radius}, {depth}, {is_back_txt}{scad_angle_suffix(angle)});'
                    )
                else:
                    back_panel_raised_lines.append(
                        f'{comment}\n        panel_raised_feature({px}, {pz}, {w}, {h}, "{hole_type}", {radius}, {depth}, {is_back_txt}{scad_angle_suffix(angle)});'
                    )
                return True
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    def append_panel_seam_cut(side, x, z, w, h, hole_type, radius, comment, angle=0.0):
        """FIX271K: lokalny prześwit styku wokół otworu panelowego."""
        clearance = 0.30
        w_eff = max(float(w) + 2 * clearance, 0.2)
        h_eff = max(float(h) + 2 * clearance, 0.2)
        r_eff = max(float(radius) + clearance, 0.0)
        is_back = "true" if side == "back" else "false"
        panel_seam_hole_cut_lines.append(
            f'{comment} / lokalny prześwit styku\n                shaped_hole_front_back({float(x)}, {float(z)}, {w_eff}, {h_eff}, "{hole_type}", {r_eff}, {is_back}{scad_angle_suffix(angle)});'
        )

    def append_corner_wrap_flat_cut(
        wall, center, z, width, h, hole_type, radius, comment,
        *, outer_sign=1.0, joins_arc=False, seam_overlap=0.18,
    ):
        """W1745C3B: płaski fragment ciągłej szczeliny bez kapsla przy łuku.

        ``outer_sign`` wskazuje stronę PRAWDZIWEGO końca szczeliny. Gdy fragment
        styka się z łukiem, jego wewnętrzny koniec jest prosty i zostaje
        wydłużony technicznie o mały overlap w stronę łuku. Outer endpoint nie
        zmienia położenia, więc logiczna długość presetu pozostaje bez zmian.
        """
        width = float(width)
        if width <= 1e-6:
            return
        sign = 1.0 if float(outer_sign) >= 0.0 else -1.0
        overlap = max(float(seam_overlap), 0.0) if joins_arc else 0.0
        cut_width = width + overlap
        cut_center = float(center) - sign * overlap / 2.0
        r = max(0.0, min(float(radius), cut_width / 2.0, float(h) / 2.0))
        if joins_arc:
            if wall == "front":
                body_lines.append(f'{comment} / fragment FRONT ciągły\n        corner_wrap_fragment_front_back({cut_center}, {z}, {cut_width}, {h}, "{hole_type}", {r}, false, {sign});')
            elif wall == "back":
                body_lines.append(f'{comment} / fragment BACK ciągły\n        corner_wrap_fragment_front_back({cut_center}, {z}, {cut_width}, {h}, "{hole_type}", {r}, true, {sign});')
            elif wall == "left":
                body_lines.append(f'{comment} / fragment LEFT ciągły\n        corner_wrap_fragment_left_right({cut_center}, {z}, {cut_width}, {h}, "{hole_type}", {r}, false, {sign});')
            elif wall == "right":
                body_lines.append(f'{comment} / fragment RIGHT ciągły\n        corner_wrap_fragment_left_right({cut_center}, {z}, {cut_width}, {h}, "{hole_type}", {r}, true, {sign});')
            return
        if wall == "front":
            body_lines.append(f'{comment} / fragment FRONT\n        shaped_hole_front_back({center}, {z}, {width}, {h}, "{hole_type}", {r}, false);')
        elif wall == "back":
            body_lines.append(f'{comment} / fragment BACK\n        shaped_hole_front_back({center}, {z}, {width}, {h}, "{hole_type}", {r}, true);')
        elif wall == "left":
            body_lines.append(f'{comment} / fragment LEFT\n        shaped_hole_left_right({center}, {z}, {width}, {h}, "{hole_type}", {r}, false);')
        elif wall == "right":
            body_lines.append(f'{comment} / fragment RIGHT\n        shaped_hole_left_right({center}, {z}, {width}, {h}, "{hole_type}", {r}, true);')


    # A42: parametryczne okucia krawędzi są przechowywane jako rekordy meta
    # w holes, ale nie są zwykłymi otworami. BODY dostaje ciągły annularny łuk
    # przez rounded corner + dwa płaskie skrzydła; LID dostaje jedną rounded ramę.
    edge_armor_configs = [h for h in holes if isinstance(h, dict) and h.get("edge_armor_config") and h.get("enabled", True) is not False]

    def _edge_even_positions(lo, hi, pitch, guard):
        lo, hi = float(lo), float(hi)
        guard = max(float(guard), 0.0)
        a, b = lo + guard, hi - guard
        if b < a:
            return []
        span = b - a
        if span < 1e-6:
            return [(a + b) / 2.0]
        n = max(1, int(round(span / max(float(pitch), 0.1))))
        if n == 1:
            return [(a + b) / 2.0]
        step = span / n
        return [a + i * step for i in range(n + 1)]

    def _edge_rivet_local(profile, total_h, head_h, diameter):
        return wallpaper_rivet_local_scad(profile, total_h, head_h, diameter, [(0.0, 0.0)])

    def _edge_body_snippet(cfg):
        W = max(float(params.get("case_w", 70.0)), 1.0)
        L = max(float(params.get("case_l", 90.0)), 1.0)
        R = max(float(params.get("corner_r", 0.0)), 0.0)
        aw = max(float(cfg.get("edge_armor_width", 5.0)), 0.5)
        depth = max(float(cfg.get("edge_armor_depth", 0.7)), 0.1)
        rivets = bool(cfg.get("edge_armor_rivets", True))
        rd = max(float(cfg.get("edge_armor_rivet_d", 2.6)), 0.5)
        pitch = max(float(cfg.get("edge_armor_rivet_pitch", 16.0)), 3.0)
        profile = str(cfg.get("edge_armor_rivet_profile", "DOME") or "DOME").upper()
        rh = max(float(cfg.get("edge_armor_rivet_height", 0.8)), 0.1)
        head = max(min(float(cfg.get("edge_armor_rivet_head_height", 0.62)), rh), 0.0)
        style = str(cfg.get("edge_armor_style", "INDUSTRIAL") or "INDUSTRIAL").upper()
        segments = cfg.get("edge_armor_segments", {}) or {}
        if R < 0.05:
            return "// A42 BODY EDGE ARMOR pominięty: corner_r < 0.05"
        corner_specs = {
            "front_left":  (-W/2+R, -L/2+R, -1, -1, 225.0),
            "front_right": ( W/2-R, -L/2+R,  1, -1, 315.0),
            "back_left":   (-W/2+R,  L/2-R, -1,  1, 135.0),
            "back_right":  ( W/2-R,  L/2-R,  1,  1,  45.0),
        }
        lines = [f"// A42 EDGE ARMOR BODY / {style} / width={aw:g} depth={depth:g}", "union() {"]
        for name, (cx, cy, sx, sy, amid) in corner_specs.items():
            rows = segments.get(name) or [[0.0, float(params.get("case_h", 30.0))]]
            for z0, z1 in rows:
                z0, z1 = float(z0), float(z1)
                hh = z1 - z0
                if hh <= 0.05:
                    continue
                qx = cx if sx > 0 else cx - (R + depth + 0.15)
                qy = cy if sy > 0 else cy - (R + depth + 0.15)
                qsize = R + depth + 0.15
                lines.append(
                    "  intersection() { difference() { "
                    f"translate([{cx:.6f},{cy:.6f},{z0:.6f}]) cylinder(r={R+depth:.6f},h={hh:.6f},$fn=32); "
                    f"translate([{cx:.6f},{cy:.6f},{z0-0.05:.6f}]) cylinder(r={max(R-0.045,0.01):.6f},h={hh+0.10:.6f},$fn=32); "
                    "} "
                    f"translate([{qx:.6f},{qy:.6f},{z0-0.05:.6f}]) cube([{qsize:.6f},{qsize:.6f},{hh+0.10:.6f}]); }}"
                )
                # Skrzydło na FRONT/BACK.
                if sy < 0:
                    wx = cx + (-sx) * aw / 2.0
                    lines.append(f"  translate([{wx:.6f},{-L/2-depth/2+0.03:.6f},{(z0+z1)/2:.6f}]) cube([{aw:.6f},{depth+0.06:.6f},{hh:.6f}],center=true);")
                else:
                    wx = cx + (-sx) * aw / 2.0
                    lines.append(f"  translate([{wx:.6f},{L/2+depth/2-0.03:.6f},{(z0+z1)/2:.6f}]) cube([{aw:.6f},{depth+0.06:.6f},{hh:.6f}],center=true);")
                # Skrzydło na LEFT/RIGHT.
                if sx < 0:
                    wy = cy + (-sy) * aw / 2.0
                    lines.append(f"  translate([{-W/2-depth/2+0.03:.6f},{wy:.6f},{(z0+z1)/2:.6f}]) cube([{depth+0.06:.6f},{aw:.6f},{hh:.6f}],center=true);")
                else:
                    wy = cy + (-sy) * aw / 2.0
                    lines.append(f"  translate([{W/2+depth/2-0.03:.6f},{wy:.6f},{(z0+z1)/2:.6f}]) cube([{depth+0.06:.6f},{aw:.6f},{hh:.6f}],center=true);")

                if rivets:
                    guard = max(rd * 1.45, 3.2)
                    z_positions = _edge_even_positions(z0, z1, pitch, guard)
                    angles = [amid]
                    if style == "CRATE HEAVY":
                        angles = [amid - 18.0, amid + 18.0]
                    for ang in angles:
                        ar = math.radians(ang)
                        nx, ny = math.cos(ar), math.sin(ar)
                        radial = R + depth - min(0.06, depth * 0.15)
                        px, py = cx + nx * radial, cy + ny * radial
                        local = _edge_rivet_local(profile, rh, head, rd)
                        if z_positions:
                            zarr = "[" + ",".join(_a45_scad_number(v) for v in z_positions) + "]"
                            lines.append(
                                f"  // A45: radialne nity A42 / {len(z_positions)} szt. / 1 for-loop\n"
                                f"  for (zz = {zarr}) translate([{px:.6f},{py:.6f},zz]) rotate([0,90,{ang:.6f}]) {local}"
                            )
        lines.append("}")
        return "\n".join(lines)

    def _edge_lid_snippet(cfg):
        W = max(float(params.get("case_w", 70.0)), 1.0)
        L = max(float(params.get("case_l", 90.0)), 1.0)
        R = max(float(params.get("corner_r", 0.0)), 0.0)
        width = max(float(cfg.get("edge_armor_width", 5.0)), 0.8)
        depth = max(float(cfg.get("edge_armor_depth", 0.7)), 0.1)
        inset = max(0.45, depth * 0.35)
        ow, ol = max(W - 2*inset, 2.0), max(L - 2*inset, 2.0)
        iw, il = max(ow - 2*width, 0.5), max(ol - 2*width, 0.5)
        orr = max(R - inset, 0.0)
        irr = max(orr - width, 0.0)
        keepouts = cfg.get("edge_armor_keepouts", []) or []
        cutters = []
        for k in keepouts:
            try:
                x, y = float(k.get("x", 0.0)), float(k.get("y", 0.0))
                kw, kh = max(float(k.get("w", 0.0)), 0.0), max(float(k.get("h", 0.0)), 0.0)
            except Exception:
                continue
            if kw > 0.05 and kh > 0.05:
                cutters.append(f"translate([{x:.6f},{y:.6f},lid_th+{depth/2:.6f}]) cube([{kw:.6f},{kh:.6f},{depth+0.40:.6f}],center=true);")
        cutter_code = " ".join(cutters)
        ring = (
            f"// A42 EDGE ARMOR LID / {str(cfg.get('edge_armor_style','INDUSTRIAL')).upper()}\n"
            "difference() { "
            f"translate([0,0,lid_th-0.04]) rounded_box({ow:.6f},{ol:.6f},{depth+0.04:.6f},{orr:.6f}); "
            f"translate([0,0,lid_th-0.10]) rounded_box({iw:.6f},{il:.6f},{depth+0.22:.6f},{irr:.6f}); "
            f"{cutter_code} }}"
        )

        if bool(cfg.get("edge_armor_rivets", True)):
            rd = max(float(cfg.get("edge_armor_rivet_d", 2.6)), 0.5)
            pitch = max(float(cfg.get("edge_armor_rivet_pitch", 16.0)), 3.0)
            profile = str(cfg.get("edge_armor_rivet_profile", "DOME") or "DOME").upper()
            rh = max(float(cfg.get("edge_armor_rivet_height", 0.8)), 0.1)
            head = max(min(float(cfg.get("edge_armor_rivet_head_height", 0.62)), rh), 0.0)
            mx, my = ow/2 - width/2, ol/2 - width/2
            xlim = max(0.0, ow/2 - max(orr, width) - width*0.25)
            ylim = max(0.0, ol/2 - max(orr, width) - width*0.25)
            pts = []
            guard = max(rd*1.2, 2.5)
            for x in _edge_even_positions(-xlim, xlim, pitch, guard):
                pts.extend([(x, -my), (x, my)])
            for y in _edge_even_positions(-ylim, ylim, pitch, guard):
                pts.extend([(-mx, y), (mx, y)])
            # Po jednym nicie w każdym zaokrąglonym narożniku.
            cr = max(min(mx, my, max(orr-width/2, width*0.45)), width*0.45)
            pts.extend([(-mx+cr*0.35,-my+cr*0.35),(mx-cr*0.35,-my+cr*0.35),(-mx+cr*0.35,my-cr*0.35),(mx-cr*0.35,my-cr*0.35)])
            filtered = []
            for x, y in pts:
                blocked = False
                for k in keepouts:
                    try:
                        if abs(x-float(k.get("x",0))) <= float(k.get("w",0))/2 and abs(y-float(k.get("y",0))) <= float(k.get("h",0))/2:
                            blocked = True; break
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                if not blocked and all((x-a)**2+(y-b)**2 >= (rd*1.25)**2 for a,b in filtered):
                    filtered.append((x,y))
            for x, y in filtered:
                wallpaper_rivet_batch_add("lid", profile, rh, head, x, y, rd)
        return ring

    for _edge_cfg in edge_armor_configs:
        scope = str(_edge_cfg.get("edge_armor_scope", "")).strip().lower()
        if scope == "body":
            body_raised_lines.append(_edge_body_snippet(_edge_cfg))
        elif scope == "lid":
            lid_raised_lines.append(_edge_lid_snippet(_edge_cfg))

    # A43: poziome, ciągłe łączenia paneli/blach dookoła całego BODY.
    # Jedna bryła rounded-rect przechodzi przez FRONT/LEFT/BACK/RIGHT i narożniki.
    panel_seam_configs = [h for h in holes if isinstance(h, dict) and h.get("panel_seam_config") and h.get("enabled", True) is not False]

    def _panel_seam_blocked(cfg, wall, axis, zc):
        for k in cfg.get("panel_seam_keepouts", []) or []:
            try:
                if str(k.get("wall", "")).lower() != wall:
                    continue
                if float(k.get("z0", -1e9)) <= zc <= float(k.get("z1", 1e9)) and abs(axis-float(k.get("a",0))) <= float(k.get("w",0))/2:
                    return True
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    def _panel_seam_cutters(cfg, zc, seam_h, depth):
        W=max(float(params.get("case_w",70.0)),1.0); L=max(float(params.get("case_l",90.0)),1.0)
        lines=[]
        for k in cfg.get("panel_seam_keepouts", []) or []:
            try:
                wall=str(k.get("wall","")).lower(); z0=float(k.get("z0",-1e9)); z1=float(k.get("z1",1e9))
                if z1 < zc-seam_h/2 or z0 > zc+seam_h/2: continue
                a=float(k.get("a",0)); w=max(float(k.get("w",0)),0.0)
            except Exception:
                continue
            if w <= .02: continue
            radial=2*(depth+1.2)
            if wall=="front": lines.append(f"translate([{a:.6f},{-L/2:.6f},{zc:.6f}]) cube([{w:.6f},{radial:.6f},{seam_h+0.35:.6f}],center=true);")
            elif wall=="back": lines.append(f"translate([{a:.6f},{L/2:.6f},{zc:.6f}]) cube([{w:.6f},{radial:.6f},{seam_h+0.35:.6f}],center=true);")
            elif wall=="left": lines.append(f"translate([{-W/2:.6f},{a:.6f},{zc:.6f}]) cube([{radial:.6f},{w:.6f},{seam_h+0.35:.6f}],center=true);")
            elif wall=="right": lines.append(f"translate([{W/2:.6f},{a:.6f},{zc:.6f}]) cube([{radial:.6f},{w:.6f},{seam_h+0.35:.6f}],center=true);")
        return lines

    def _panel_seam_ring(cfg, zc):
        W=max(float(params.get("case_w",70.0)),1.0); L=max(float(params.get("case_l",90.0)),1.0); R=max(float(params.get("corner_r",0.0)),0.0)
        h=max(float(cfg.get("panel_seam_height",0.9)),0.2); depth=max(float(cfg.get("panel_seam_depth",0.45)),0.05)
        mode=str(cfg.get("panel_seam_mode","recess") or "recess").lower(); style=str(cfg.get("panel_seam_style","SINGLE SEAM") or "SINGLE SEAM").upper()
        z0=zc-h/2
        cutters=_panel_seam_cutters(cfg,zc,h,depth)
        if mode=="raised":
            ow,ol,orr=W+2*depth,L+2*depth,R+depth
            iw,il,irr=max(W-0.08,.2),max(L-0.08,.2),max(R-0.04,0)
        else:
            ow,ol,orr=W+0.10,L+0.10,R+0.05
            iw,il,irr=max(W-2*depth,.2),max(L-2*depth,.2),max(R-depth,0)
        code=[f"// A43 CONTINUOUS PANEL SEAM / {style} / {mode} / Z={zc:g}","difference() {",
              f"  translate([0,0,{z0:.6f}]) rounded_box({ow:.6f},{ol:.6f},{h:.6f},{orr:.6f});",
              f"  translate([0,0,{z0-0.06:.6f}]) rounded_box({iw:.6f},{il:.6f},{h+0.12:.6f},{irr:.6f});"]
        code += ["  "+x for x in cutters]
        code.append("}")
        return "\n".join(code)

    for _seam_cfg in panel_seam_configs:
        levels=_seam_cfg.get("panel_seam_levels") or [_seam_cfg.get("panel_seam_center_z", params.get("case_h",30)/2)]
        mode=str(_seam_cfg.get("panel_seam_mode","recess") or "recess").lower()
        for _zc in levels:
            try: zc=float(_zc)
            except Exception: continue
            block=_panel_seam_ring(_seam_cfg,zc)
            if mode=="raised": body_raised_lines.append(block)
            else: body_lines.append(block)

            if bool(_seam_cfg.get("panel_seam_rivets",False)):
                W=max(float(params.get("case_w",70.0)),1.0); L=max(float(params.get("case_l",90.0)),1.0); R=max(float(params.get("corner_r",0.0)),0.0)
                rd=max(float(_seam_cfg.get("panel_seam_rivet_d",2.6)),.5); pitch=max(float(_seam_cfg.get("panel_seam_rivet_pitch",17.0)),3.0)
                profile=str(_seam_cfg.get("panel_seam_rivet_profile","DOME") or "DOME").upper(); rh=max(float(_seam_cfg.get("panel_seam_rivet_height",.82)),.1); head=max(min(float(_seam_cfg.get("panel_seam_rivet_head_height",.64)),rh),0)
                guard=max(rd*1.4,3.0)
                for x in _edge_even_positions(-W/2+R, W/2-R, pitch, guard):
                    if not _panel_seam_blocked(_seam_cfg,"front",x,zc): wallpaper_rivet_batch_add("front",profile,rh,head,x,zc,rd)
                    if not _panel_seam_blocked(_seam_cfg,"back",x,zc): wallpaper_rivet_batch_add("back",profile,rh,head,x,zc,rd)
                for y in _edge_even_positions(-L/2+R, L/2-R, pitch, guard):
                    if not _panel_seam_blocked(_seam_cfg,"left",y,zc): wallpaper_rivet_batch_add("left",profile,rh,head,y,zc,rd)
                    if not _panel_seam_blocked(_seam_cfg,"right",y,zc): wallpaper_rivet_batch_add("right",profile,rh,head,y,zc,rd)
                if R>.05:
                    local=_edge_rivet_local(profile,rh,head,rd); radial=R+(float(_seam_cfg.get("panel_seam_depth",.45)) if mode=="raised" else 0.0)-min(.04,max(float(_seam_cfg.get("panel_seam_depth",.45)),.05)*.1)
                    specs=[(-W/2+R,-L/2+R,225.0),(W/2-R,-L/2+R,315.0),(-W/2+R,L/2-R,135.0),(W/2-R,L/2-R,45.0)]
                    corner_lines=[]
                    for cx,cy,ang in specs:
                        ar=math.radians(ang); px=cx+math.cos(ar)*radial; py=cy+math.sin(ar)*radial
                        corner_lines.append(f"translate([{px:.6f},{py:.6f},{zc:.6f}]) rotate([0,90,{ang:.6f}]) {local}")
                    body_raised_lines.append("// A43 narożne nity ciągłego seam\nunion() {\n  "+"\n  ".join(corner_lines)+"\n}")

    def _append_wall_feature(
        wall_name, feature_mode, x, y, z, w, h, hole_type, radius,
        depth, comment, panel_inside, angle, group_role,
    ):
        """Dodaje pojedynczy cut/recess/raised do właściwej ściany/panelu."""
        if wall_name == "front":
            panel_owned = hole_intersects_panel_area("front", x, z, w, h, angle)
            panel_available = params.get("front_panel_enabled", False) and params.get("front_panel_copy_holes", True)

            if feature_mode == "cut":
                # Otwór na wylot: stara ochrona FIX139 zostaje.
                # Jeśli otwór należy do panelu, nie wycinamy drugi raz body/ramki.
                if panel_available and panel_owned:
                    append_panel_feature("front", x, z, w, h, hole_type, radius, feature_mode, depth, comment, panel_inside, angle, group_role)
                    append_panel_seam_cut("front", x, z, w, h, hole_type, radius, comment, angle)
                if not panel_owned or not panel_available:
                    body_lines.append(
                        f'{comment}\n        shaped_hole_front_back({x}, {z}, {w}, {h}, "{hole_type}", {radius}, false{scad_angle_suffix(angle)});'
                    )

            elif feature_mode == "recess":
                # W1746A5: w panelu scalonym element należący do obszaru panelu
                # jest już częścią tej samej ściany BODY. Nie wolno najpierw
                # wykonywać starego wgłębienia od strony zewnętrznej, a potem
                # dodawać drugiej kopii po stronie inside — dawało to małą
                # „kropkę”/ślad na froncie. Dla panelu klasycznego zachowujemy
                # historyczne zachowanie: wgłębienie body + kopia na panelu.
                integrated_owned = (
                    panel_available and panel_owned
                    and str(params.get("front_panel_mount", "") or "").strip().lower()
                    == "scalony — udawany panel w ścianie"
                )
                if integrated_owned:
                    append_panel_feature("front", x, z, w, h, hole_type, radius, feature_mode, depth, comment, panel_inside, angle, group_role)
                else:
                    recess_module = "shaped_recess_front_back_inside_preserve_outer_skin" if group_role == "round_switch_body_recess" else "shaped_recess_front_back"
                    body_lines.append(
                        f'{comment}\n        {recess_module}({x}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, false{scad_angle_suffix(angle)});'
                    )
                    if panel_available and panel_owned:
                        append_panel_feature("front", x, z, w, h, hole_type, radius, feature_mode, depth, comment, panel_inside, angle, group_role)

            else:
                # W1746A5: analogicznie dla wypukłości. W trybie scalonym
                # append_panel_feature() wybiera poprawne lico (inside/outside),
                # więc nie dodajemy już równoległej starej kopii na outer face.
                integrated_owned = (
                    panel_available and panel_owned
                    and str(params.get("front_panel_mount", "") or "").strip().lower()
                    == "scalony — udawany panel w ścianie"
                )
                if integrated_owned:
                    append_panel_feature("front", x, z, w, h, hole_type, radius, feature_mode, depth, comment, panel_inside, angle, group_role)
                else:
                    body_raised_lines.append(
                        f'{comment}\n    shaped_raised_front_back({x}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, false{scad_angle_suffix(angle)});'
                    )
                    if panel_available and panel_owned:
                        append_panel_feature("front", x, z, w, h, hole_type, radius, feature_mode, depth, comment, panel_inside, angle, group_role)

        elif wall_name == "back":
            panel_owned = hole_intersects_panel_area("back", x, z, w, h, angle)
            panel_available = params.get("back_panel_enabled", False) and params.get("back_panel_copy_holes", True)

            if feature_mode == "cut":
                # Otwór na wylot: stara ochrona FIX139 zostaje.
                if panel_available and panel_owned:
                    append_panel_feature("back", x, z, w, h, hole_type, radius, feature_mode, depth, comment, panel_inside, angle, group_role)
                    append_panel_seam_cut("back", x, z, w, h, hole_type, radius, comment, angle)
                if not panel_owned or not panel_available:
                    body_lines.append(
                        f'{comment}\n        shaped_hole_front_back({x}, {z}, {w}, {h}, "{hole_type}", {radius}, true{scad_angle_suffix(angle)});'
                    )

            elif feature_mode == "recess":
                # W1746A5: panel scalony nie ma drugiego, niezależnego lica.
                # Element panelowy generujemy dokładnie raz, po właściwej stronie.
                integrated_owned = (
                    panel_available and panel_owned
                    and str(params.get("back_panel_mount", "") or "").strip().lower()
                    == "scalony — udawany panel w ścianie"
                )
                if integrated_owned:
                    append_panel_feature("back", x, z, w, h, hole_type, radius, feature_mode, depth, comment, panel_inside, angle, group_role)
                else:
                    recess_module = "shaped_recess_front_back_inside_preserve_outer_skin" if group_role == "round_switch_body_recess" else "shaped_recess_front_back"
                    body_lines.append(
                        f'{comment}\n        {recess_module}({x}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, true{scad_angle_suffix(angle)});'
                    )
                    if panel_available and panel_owned:
                        append_panel_feature("back", x, z, w, h, hole_type, radius, feature_mode, depth, comment, panel_inside, angle, group_role)

            else:
                integrated_owned = (
                    panel_available and panel_owned
                    and str(params.get("back_panel_mount", "") or "").strip().lower()
                    == "scalony — udawany panel w ścianie"
                )
                if integrated_owned:
                    append_panel_feature("back", x, z, w, h, hole_type, radius, feature_mode, depth, comment, panel_inside, angle, group_role)
                else:
                    body_raised_lines.append(
                        f'{comment}\n    shaped_raised_front_back({x}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, true{scad_angle_suffix(angle)});'
                    )
                    if panel_available and panel_owned:
                        append_panel_feature("back", x, z, w, h, hole_type, radius, feature_mode, depth, comment, panel_inside, angle, group_role)

        elif wall_name == "panel_front":
            # Bezpośredni element panelu: tylko panel, niezależnie od kopiowania front/back.
            append_panel_feature("front", x, z, w, h, hole_type, radius, feature_mode, depth, comment, panel_inside, angle, group_role)
            if feature_mode == "cut":
                append_panel_seam_cut("front", x, z, w, h, hole_type, radius, comment, angle)

        elif wall_name == "panel_back":
            # Bezpośredni element panelu: tylko panel, niezależnie od kopiowania front/back.
            append_panel_feature("back", x, z, w, h, hole_type, radius, feature_mode, depth, comment, panel_inside, angle, group_role)
            if feature_mode == "cut":
                append_panel_seam_cut("back", x, z, w, h, hole_type, radius, comment, angle)

        elif wall_name == "left":
            if feature_mode == "cut":
                body_lines.append(
                    f'{comment}\n        shaped_hole_left_right({y}, {z}, {w}, {h}, "{hole_type}", {radius}, false{scad_angle_suffix(angle)});'
                )
            elif feature_mode == "recess":
                body_lines.append(
                    f'{comment}\n        shaped_recess_left_right({y}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, false{scad_angle_suffix(angle)});'
                )
            else:
                body_raised_lines.append(
                    f'{comment}\n    shaped_raised_left_right({y}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, false{scad_angle_suffix(angle)});'
                )

        elif wall_name == "right":
            if feature_mode == "cut":
                body_lines.append(
                    f'{comment}\n        shaped_hole_left_right({y}, {z}, {w}, {h}, "{hole_type}", {radius}, true{scad_angle_suffix(angle)});'
                )
            elif feature_mode == "recess":
                body_lines.append(
                    f'{comment}\n        shaped_recess_left_right({y}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, true{scad_angle_suffix(angle)});'
                )
            else:
                body_raised_lines.append(
                    f'{comment}\n    shaped_raised_left_right({y}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, true{scad_angle_suffix(angle)});'
                )

        elif wall_name == "front_inside":
            if feature_mode == "cut":
                body_lines.append(
                    f'{comment}\n        shaped_hole_front_back({x}, {z}, {w}, {h}, "{hole_type}", {radius}, false{scad_angle_suffix(angle)});'
                )
            elif feature_mode == "recess":
                body_lines.append(
                    f'{comment}\n        shaped_recess_front_back_inside({x}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, false{scad_angle_suffix(angle)});'
                )
            else:
                body_raised_lines.append(
                    f'{comment}\n    shaped_raised_front_back_inside({x}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, false{scad_angle_suffix(angle)});'
                )

        elif wall_name == "back_inside":
            if feature_mode == "cut":
                body_lines.append(
                    f'{comment}\n        shaped_hole_front_back({x}, {z}, {w}, {h}, "{hole_type}", {radius}, true{scad_angle_suffix(angle)});'
                )
            elif feature_mode == "recess":
                body_lines.append(
                    f'{comment}\n        shaped_recess_front_back_inside({x}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, true{scad_angle_suffix(angle)});'
                )
            else:
                body_raised_lines.append(
                    f'{comment}\n    shaped_raised_front_back_inside({x}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, true{scad_angle_suffix(angle)});'
                )

        elif wall_name == "left_inside":
            if feature_mode == "cut":
                body_lines.append(
                    f'{comment}\n        shaped_hole_left_right({y}, {z}, {w}, {h}, "{hole_type}", {radius}, false{scad_angle_suffix(angle)});'
                )
            elif feature_mode == "recess":
                body_lines.append(
                    f'{comment}\n        shaped_recess_left_right_inside({y}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, false{scad_angle_suffix(angle)});'
                )
            else:
                body_raised_lines.append(
                    f'{comment}\n    shaped_raised_left_right_inside({y}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, false{scad_angle_suffix(angle)});'
                )

        elif wall_name == "right_inside":
            if feature_mode == "cut":
                body_lines.append(
                    f'{comment}\n        shaped_hole_left_right({y}, {z}, {w}, {h}, "{hole_type}", {radius}, true{scad_angle_suffix(angle)});'
                )
            elif feature_mode == "recess":
                body_lines.append(
                    f'{comment}\n        shaped_recess_left_right_inside({y}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, true{scad_angle_suffix(angle)});'
                )
            else:
                body_raised_lines.append(
                    f'{comment}\n    shaped_raised_left_right_inside({y}, {z}, {w}, {h}, "{hole_type}", {radius}, {depth}, true{scad_angle_suffix(angle)});'
                )

        elif wall_name == "lid":
            if feature_mode == "cut":
                lid_lines.append(
                    f'{comment}\n        shaped_hole_lid({x}, {y}, {w}, {h}, "{hole_type}", {radius}{scad_angle_suffix(angle)});'
                )
            elif feature_mode == "recess":
                lid_lines.append(
                    f'{comment}\n        shaped_recess_lid({x}, {y}, {w}, {h}, "{hole_type}", {radius}, {depth}{scad_angle_suffix(angle)});'
                )
            else:
                lid_raised_lines.append(
                    f'{comment}\n        shaped_raised_lid({x}, {y}, {w}, {h}, "{hole_type}", {radius}, {depth}{scad_angle_suffix(angle)});'
                )

        elif wall_name == "lid_inside":
            # FIX239L: otwory/presety od środka LID nie mogą znikać z generatora.
            if feature_mode == "cut":
                lid_lines.append(
                    f'{comment}\n        shaped_hole_lid({x}, {y}, {w}, {h}, "{hole_type}", {radius}{scad_angle_suffix(angle)});'
                )
            elif feature_mode == "recess":
                lid_lines.append(
                    f'{comment}\n        shaped_recess_lid_inside({x}, {y}, {w}, {h}, "{hole_type}", {radius}, {depth}{scad_angle_suffix(angle)});'
                )
            else:
                lid_raised_lines.append(
                    f'{comment}\n        shaped_raised_lid_inside({x}, {y}, {w}, {h}, "{hole_type}", {radius}, {depth}{scad_angle_suffix(angle)});'
                )
        elif wall_name == "bottom":
            # FIX239L: otwory/presety na spodzie body muszą trafić do SCAD.
            if feature_mode == "cut":
                body_lines.append(
                    f'{comment}\n        shaped_hole_bottom({x}, {y}, {w}, {h}, "{hole_type}", {radius}{scad_angle_suffix(angle)});'
                )
                body_final_cut_lines.append(
                    f'{comment} / finalny przelot przez dodatki BODY\n        shaped_hole_bottom_final_stack({x}, {y}, {w}, {h}, "{hole_type}", {radius}{scad_angle_suffix(angle)});'
                )
            elif feature_mode == "recess":
                body_lines.append(
                    f'{comment}\n        shaped_recess_bottom({x}, {y}, {w}, {h}, "{hole_type}", {radius}, {depth}{scad_angle_suffix(angle)});'
                )
            else:
                body_raised_lines.append(
                    f'{comment}\n    shaped_raised_bottom({x}, {y}, {w}, {h}, "{hole_type}", {radius}, {depth}{scad_angle_suffix(angle)});'
                )

        elif wall_name == "bottom_inside":
            # FIX271ZV: elementy od srodka dna BODY nie moga znikac z eksportu.
            if feature_mode == "cut":
                body_lines.append(
                    f'{comment}\n        shaped_hole_bottom({x}, {y}, {w}, {h}, "{hole_type}", {radius}{scad_angle_suffix(angle)});'
                )
                body_final_cut_lines.append(
                    f'{comment} / finalny przelot przez dodatki BODY\n        shaped_hole_bottom_final_stack({x}, {y}, {w}, {h}, "{hole_type}", {radius}{scad_angle_suffix(angle)});'
                )
            elif feature_mode == "recess":
                body_lines.append(
                    f'{comment}\n        shaped_recess_bottom_inside({x}, {y}, {w}, {h}, "{hole_type}", {radius}, {depth}{scad_angle_suffix(angle)});'
                )
            else:
                body_raised_lines.append(
                    f'{comment}\n    shaped_raised_bottom_inside({x}, {y}, {w}, {h}, "{hole_type}", {radius}, {depth}{scad_angle_suffix(angle)});'
                )

    def _process_single_hole(hole):
        """Normalizuje jeden element i zachowuje legacy routing SCAD."""
        enabled = hole.get("enabled", True)
        if not enabled:
            return
        if bool(hole.get("edge_armor_config", False)) or bool(hole.get("panel_seam_config", False)):
            return

        name = str(hole.get("name", "element")).replace('"', "'")
        wall_name = str(hole.get("wall", "front") or "front").strip().lower()
        hole_type = str(hole.get("type", "rect") or "rect").strip().lower()
        feature_mode = str(hole.get("feature_mode", hole.get("mode", "cut")) or "cut").strip().lower()
        feature_aliases = {
            "otwór na wylot": "cut", "otwor na wylot": "cut", "hole": "cut",
            "wycięcie": "cut", "wyciecie": "cut", "wycinany na wylot": "cut",
            "wgłębienie / kieszeń": "recess", "wglebienie / kieszen": "recess",
            "wgłębienie": "recess", "wglebienie": "recess", "pocket": "recess",
            "element wypukły": "raised", "wypukły": "raised", "wypukly": "raised",
            "add": "raised", "boss": "raised",
        }
        feature_mode = feature_aliases.get(feature_mode, feature_mode)
        if feature_mode not in ["cut", "recess", "raised"]:
            feature_mode = "cut"

        if hole_type not in allowed_shapes:
            hole_type = "rect"

        x = float(hole.get("x", 0))
        y = float(hole.get("y", 0))
        z = float(hole.get("z", 10))
        w = float(hole.get("w", 10))
        h = float(hole.get("h", 5))
        radius = float(hole.get("radius", 0))
        angle = float(hole.get("rotate", hole.get("rotation", 0.0)) or 0.0)
        # Normalizacja tylko dla stabilnego, czytelnego SCAD; zachowuje ten sam kierunek.
        angle = ((angle + 180.0) % 360.0) - 180.0
        if abs(angle) < 1e-9:
            angle = 0.0
        depth = max(float(hole.get("feature_depth", hole.get("depth", 1))), 0.01)
        panel_feature_side = str(hole.get("panel_feature_side", "outside") or "outside").strip().lower()
        # FIX275D: strona inside musi należeć do całej grupy gniazda switcha,
        # a nie wyłącznie do pierwotnego elementu circle. Po zmianie typu
        # wgłębienia na rounded/rect element nadal pozostaje częścią tej samej
        # grupy i ma być generowany od strony wewnętrznej panelu.
        group_role = str(hole.get("group_role", "") or "").strip().lower()
        group_name = str(hole.get("group_name", "") or "").strip().lower()
        switch_group_inside = (
            group_role.startswith("tact6_")
            or group_role.startswith("round_switch_")
            or group_role.startswith("perp_pcb_")
            or "tact switch 6x6" in group_name
            or "mikroswitch okrągły" in group_name
        )
        panel_inside = panel_feature_side == "inside" or switch_group_inside

        if hole_type == "circle":
            h = w

        max_radius = max(min(w, h) / 2 - 0.01, 0)
        radius = max(0, min(radius, max_radius))

        mode_label = {
            "cut": "otwór",
            "recess": "wgłębienie",
            "raised": "wypukłe",
        }.get(feature_mode, "otwór")
        comment = f'// {name} / {mode_label}'

        # W1746A5: osierocony detal wypukły całkowicie schowany w otworze
        # scalonego FRONT/BACK nie ma fizycznej stopy w materiale. Pomijamy go,
        # aby nie pojawiał się w świetle okna jako pojedyncza „kropka”.
        if feature_mode == "raised":
            _owner_side = _panel_side_for_wall(wall_name)
            _owned_by_integrated = False
            if _owner_side and _integrated_side(_owner_side):
                if wall_name == f"panel_{_owner_side}":
                    _owned_by_integrated = True
                elif wall_name == _owner_side:
                    _owned_by_integrated = hole_intersects_panel_area(_owner_side, x, z, w, h, angle)
            if _owned_by_integrated and _orphan_raised_in_integrated_cut(_owner_side, x, z, w, h, hole_type, angle):
                body_raised_lines.append(f'{comment} / W1746A5 pominięty: cały fundament leży w otworze panelu scalonego')
                return

        # W1745O2: dla tapety bez panelu FRONT/BACK nie tworzymy setek
        # osobnych brył 3D. Zachowujemy stary tor dla paneli, bo tam jeden
        # element może zostać przekierowany/kopiowany do osobnej płytki.
        is_wallpaper = bool(hole.get("wallpaper_generated", False))
        wallpaper_batch_allowed = wall_name in {"lid", "bottom", "left", "right", "front", "back"}
        if wall_name == "front" and params.get("front_panel_enabled", False) and params.get("front_panel_copy_holes", True):
            wallpaper_batch_allowed = False
        if wall_name == "back" and params.get("back_panel_enabled", False) and params.get("back_panel_copy_holes", True):
            wallpaper_batch_allowed = False
        if is_wallpaper and wallpaper_batch_allowed:
            if wall_name in {"front", "back"}:
                a, b = x, z
            elif wall_name in {"left", "right"}:
                a, b = y, z
            else:
                a, b = x, y
            rivet_profile = str(hole.get("rivet_profile", "FLAT") or "FLAT").strip().upper()
            is_3d_rivet = bool(
                hole.get("wallpaper_rivet_head", False)
                and feature_mode == "raised" and hole_type == "circle"
                and rivet_profile in {"DOME", "COUNTERSUNK"}
            )
            if is_3d_rivet:
                wallpaper_rivet_batch_add(
                    wall_name, rivet_profile, depth,
                    float(hole.get("rivet_head_height", 0.0) or 0.0),
                    a, b, w,
                )
            else:
                wallpaper_batch_add(wall_name, feature_mode, depth, a, b, w, h, hole_type, radius, angle, flat_clip=bool(hole.get("wallpaper_riveted_metal", False)))
            return

        # W1745C: jedna szczelina może przebiegać przez płaską ścianę,
        # cylindryczny narożnik i sąsiednią ścianę. Generator SCAD odtwarza
        # plan z logicznej pełnej długości, więc nie zależy od uproszczonego
        # podglądu 2D/WebGL.
        if bool(hole.get("corner_wrap_active", False)) and abs(angle) < 1e-9 and feature_mode == "cut" and wall_name in {"front", "back", "left", "right"}:
            try:
                wrap_base = dict(hole)
                src_axis = str(hole.get("corner_wrap_source_axis", "") or "")
                if src_axis in ("x", "y"):
                    wrap_base[src_axis] = float(hole.get("corner_wrap_logical_center", wrap_base.get(src_axis, 0.0)))
                wrap_base["w"] = float(hole.get("corner_wrap_original_w", wrap_base.get("w", w)))
                wrap_base["radius"] = float(hole.get("corner_wrap_original_radius", wrap_base.get("radius", radius)))
                plan = vertical_corner_wrap_plan(
                    wrap_base,
                    target_wall=str(hole.get("corner_wrap_target_wall", "") or ""),
                    case_w=float(params.get("case_w", 0.0)),
                    case_l=float(params.get("case_l", 0.0)),
                    case_h=float(params.get("case_h", 0.0)),
                    corner_r=float(params.get("corner_r", 0.0)),
                    margin=max(float(hole.get("corner_wrap_margin", 0.8) or 0.0), 0.0),
                )
            except Exception:
                plan = {"supported": False}
            if plan.get("supported"):
                wrap_z = float(plan.get("safe_z", z) or z)
                arc_present = float(plan.get("arc_length", 0.0) or 0.0) > 1e-6
                source_present = float(plan.get("source_w", 0.0) or 0.0) > 1e-6
                target_present = float(plan.get("target_w", 0.0) or 0.0) > 1e-6
                append_corner_wrap_flat_cut(
                    str(plan.get("source_wall")), float(plan.get("source_center", 0.0)), wrap_z,
                    float(plan.get("source_w", 0.0)), h, hole_type, radius, comment,
                    outer_sign=float(plan.get("source_sign", 1.0) or 1.0),
                    joins_arc=bool(arc_present and source_present),
                )
                if arc_present:
                    body_lines.append(
                        f'{comment} / łuk narożnika\n        corner_wrap_arc_cut('
                        f'{float(plan.get("corner_cx", 0.0))}, {float(plan.get("corner_cy", 0.0))}, {wrap_z}, {h}, '
                        f'{float(plan.get("arc_a0_deg", 0.0))}, {float(plan.get("arc_a1_deg", 0.0))});'
                    )
                append_corner_wrap_flat_cut(
                    str(plan.get("target_wall")), float(plan.get("target_center", 0.0)), wrap_z,
                    float(plan.get("target_w", 0.0)), h, hole_type, radius, comment,
                    outer_sign=float(plan.get("target_sign", 1.0) or 1.0),
                    joins_arc=bool(arc_present and target_present),
                )
                return

        _append_wall_feature(
            wall_name, feature_mode, x, y, z, w, h, hole_type, radius,
            depth, comment, panel_inside, angle, group_role,
        )

    for hole in holes:
        _process_single_hole(hole)

    # W1745O2: dopiero po przejściu listy tworzymy po jednej bryle 3D
    # na ścianę/tryb/głębokość. Dzięki temu 210 HEX na LID daje jeden
    # linear_extrude zamiast 210 ekstrudowanych cutterów.
    def _flush_wallpaper_batches():
        """Publikuje zebrane batche 2D w historycznej kolejności."""
        for (wall, batch_mode, batch_depth, flat_clip), groups in wallpaper_2d_batches.items():
            block = wallpaper_batch_scad(wall, batch_mode, batch_depth, groups, flat_clip=flat_clip)
            if wall == "lid":
                if batch_mode == "raised":
                    lid_raised_lines.append(block)
                else:
                    lid_lines.append(block)
            elif wall == "bottom":
                if batch_mode == "cut":
                    normal, final = block
                    body_lines.append(normal)
                    body_final_cut_lines.append(final)
                elif batch_mode == "raised":
                    body_raised_lines.append(block)
                else:
                    body_lines.append(block)
            else:
                if batch_mode == "raised":
                    body_raised_lines.append(block)
                else:
                    body_lines.append(block)

    _flush_wallpaper_batches()

    # A41E: główki DOME/COUNTERSUNK pozostają jedną logiczną grupą na
    # ścianę/średnicę/profil. Linie i płaskie detale nadal używają W1745O2.
    def _flush_rivet_batches():
        """Publikuje zebrane batche nitów 3D w historycznej kolejności."""
        for (wall, profile, total_h, head_h, diameter), positions in wallpaper_rivet_batches.items():
            block = wallpaper_rivet_batch_scad(wall, profile, total_h, head_h, diameter, positions)
            if wall == "lid":
                lid_raised_lines.append(block)
            else:
                body_raised_lines.append(block)

    _flush_rivet_batches()

    return {
        "body_holes_scad": "\n\n        ".join(body_lines) if body_lines else "// brak dodatkowych wycięć/wgłębień w ścianach",
        "body_final_cuts_scad": "\n\n        ".join(body_final_cut_lines) if body_final_cut_lines else "// brak finalnych przelotow przez dodatki BODY",
        "lid_holes_scad": "\n\n        ".join(lid_lines) if lid_lines else "// brak dodatkowych wycięć/wgłębień w pokrywie",
        "body_raised_scad": "\n\n    ".join(body_raised_lines) if body_raised_lines else "// brak wypukłych elementów na obudowie",
        "lid_raised_scad": "\n\n        ".join(lid_raised_lines) if lid_raised_lines else "// brak wypukłych elementów na pokrywie",
        "front_panel_holes_scad": "\n\n            ".join(front_panel_lines) if front_panel_lines else "// brak otworów/wgłębień w panelu front",
        "back_panel_holes_scad": "\n\n            ".join(back_panel_lines) if back_panel_lines else "// brak otworów/wgłębień w panelu back",
        "panel_seam_hole_cuts_scad": "\n\n                ".join(panel_seam_hole_cut_lines) if panel_seam_hole_cut_lines else "// brak lokalnych wycięć styku dla otworów panelowych",
        "integrated_panel_final_cuts_scad": "\n\n        ".join(integrated_panel_final_cut_lines) if integrated_panel_final_cut_lines else "// brak finalnych przelotów panelu scalonego",
        "front_panel_raised_scad": "\n\n        ".join(front_panel_raised_lines) if front_panel_raised_lines else "// brak wypukłych elementów na panelu front",
        "back_panel_raised_scad": "\n\n        ".join(back_panel_raised_lines) if back_panel_raised_lines else "// brak wypukłych elementów na panelu back",
    }

