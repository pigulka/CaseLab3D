"""
FIX278W1550 MEGA — wydzielony rdzeń generowania geometrii OpenSCAD.

R3.4: generator nie importuje warstwy ``caselab_app`` i nie mutuje globalnego
namespace'u. Zależności aplikacyjne potrzebne przez referencyjne bryły LID są
przekazywane jawnie przez ``ScadGenerationContext``.
"""

import json
import math
import textwrap
from pathlib import Path

from caselab_core.tilting_display_assembly import make_tilting_display_print_scad
from caselab_core.text_aliases import merge_text_aliases
from caselab_geometry.cantilever_snap_planner import block_reasons as cantilever_block_reasons
from caselab_geometry.lightpipe_insert import make_project_lightpipe_scad
from caselab_geometry.parameter_contract import prepare_geometry_params
from caselab_geometry.scad_holes import holes_to_scad
from caselab_geometry.scad_texts import scad_escape_text, texts_to_scad
from caselab_geometry.scad_context import (
    GeometryContext,
    round_post_circle_safe_diameter,
)


def _require_context(context):
    if not isinstance(context, GeometryContext):
        raise TypeError(
            "generate_rectangular_scad() wymaga jawnego "
            "context=GeometryContext"
        )
    return context


def generate_round_scad(params, export_mode="assembly"):
    """FIX270: pełny generator SCAD obudowy okrągłej z otworami i napisami."""
    params = prepare_geometry_params(params, shape="round")
    params.setdefault("round_d", params.get("case_w", 80))
    params.setdefault("round_wall", params.get("wall_front", 2.4))
    params.setdefault("round_post_count", 4)
    params.setdefault("round_post_circle_d", max(float(params.get("round_d", 80)) - 22, 10))
    params.setdefault("round_lid_style", "inner_rim")

    # W1746B3J: osobny wydruk / cache light-pipe działa również dla projektu
    # okrągłego. Dla LID/BOTTOM transform jest identyczny; ściany pionowe
    # pozostają domeną prostokątnej geometrii obudowy.
    if export_mode in {"lightpipe", "lightpipe_clear", "lightpipe_holder", "lightpipe_pair", "lightpipe_body_part", "lightpipe_lid_part", "lightpipe_holder_body_part", "lightpipe_holder_lid_part", "lightpipe_assembly", "lightpipe_holder_assembly", "lightpipe_complete_assembly"}:
        lp_params = dict(params)
        lp_d = float(lp_params.get("round_d", lp_params.get("case_w", 80)))
        lp_wall = float(lp_params.get("round_wall", lp_params.get("wall_front", 2.4)))
        lp_params.setdefault("case_w", lp_d); lp_params.setdefault("case_l", lp_d)
        for _wk in ("wall_front", "wall_back", "wall_left", "wall_right"):
            lp_params.setdefault(_wk, lp_wall)
        block = make_project_lightpipe_scad(lp_params)
        module = {
            "lightpipe": "lightpipe_print_set",
            "lightpipe_clear": "lightpipe_clear_print_set",
            "lightpipe_holder": "lightpipe_holder_print_set",
            "lightpipe_pair": "lightpipe_pair_print_set",
            "lightpipe_body_part": "lightpipe_body_part",
            "lightpipe_lid_part": "lightpipe_lid_part",
            "lightpipe_holder_body_part": "lightpipe_holder_body_part",
            "lightpipe_holder_lid_part": "lightpipe_holder_lid_part",
            "lightpipe_assembly": "lightpipe_assembly",
            "lightpipe_holder_assembly": "lightpipe_holder_assembly",
            "lightpipe_complete_assembly": "lightpipe_complete_assembly",
        }[export_mode]
        return f"// W1746B3P — dwuczęściowy light-pipe\n$fn={max(16, int(float(lp_params.get('fn', 64) or 64)))};\n{block}\n{module}();\n"

    d = float(params.get("round_d", 80))
    h = float(params.get("case_h", 35))
    wall = float(params.get("round_wall", params.get("wall_front", 2.4)))
    bottom = float(params.get("bottom", 2.4))
    lid_th = float(params.get("lid_th", 2.4))
    gap = float(params.get("lid_gap", 0.3))
    rim_h = float(params.get("lid_rim_h", 4.0))
    rim_wall = float(params.get("lid_rim_wall", 1.6))
    post_count = int(float(params.get("round_post_count", 4)))
    if post_count not in [3, 4, 6]:
        post_count = 4
    post_circle_d = float(params.get("round_post_circle_d", max(d - 22, 10)))
    body_post_d = float(params.get("body_post_d", params.get("post_d", 7.0)))
    body_post_h = float(params.get("body_post_h", params.get("post_h", 10.0)))
    body_post_hole_d = float(params.get("body_post_hole_d", params.get("post_hole_d", params.get("screw_hole_d", 2.8))))
    screw_head_d = float(params.get("screw_head_d", 6.0))
    clearance = float(params.get("clearance", 0.25))
    body_posts = bool(params.get("body_posts", True))
    lid_mount_holes = bool(params.get("lid_mount_holes", True))

    construction_mode = str(params.get("shell_construction_mode", "klasyczna BODY + LID"))
    two_halves = "2 połówki" in construction_mode.lower() or "2 polowki" in construction_mode.lower()
    split_z = min(max(float(params.get("shell_split_z", h / 2.0)), bottom + 0.4), h - 1.2)
    upper_top_th = min(max(float(params.get("shell_upper_top_th", lid_th)), 0.8), max(h - split_z - 0.4, 0.8))
    preview_gap = float(params.get("shell_preview_gap", 8.0))
    joint_enabled = bool(params.get("shell_joint_enabled", True))
    joint_h = max(float(params.get("shell_joint_h", 2.0)), 0.2)
    joint_th = max(float(params.get("shell_joint_th", 1.2)), 0.2)
    joint_clearance = max(float(params.get("shell_joint_clearance", 0.30)), 0.0)
    snap_enabled = bool(params.get("shell_snap_enabled", True))
    snap_d = max(float(params.get("shell_snap_d", 1.6)), 0.2)
    snap_projection = max(float(params.get("shell_snap_projection", 0.45)), 0.0)
    snap_clearance = max(float(params.get("shell_snap_clearance", 0.20)), 0.0)
    snap_lr = bool(params.get("shell_snap_lr", True))
    snap_fb = bool(params.get("shell_snap_fb", True))
    thread_enabled = bool(params.get("round_thread_enabled", False))
    thread_pitch = max(float(params.get("round_thread_pitch", 4.0)), 1.5)
    thread_depth = max(float(params.get("round_thread_depth", 0.8)), 0.25)
    thread_h = max(float(params.get("round_thread_h", 6.0)), thread_pitch)
    thread_clearance = max(float(params.get("round_thread_clearance", 0.35)), 0.05)
    thread_starts = max(1, min(int(float(params.get("round_thread_starts", 1))), 3))

    round_holes = [i for i in (params.get("holes", []) or []) if isinstance(i, dict) and i.get("enabled", True) is not False]
    round_texts = [i for i in merge_text_aliases(params) if isinstance(i, dict) and i.get("enabled", True) is not False]

    def num(value, default=0.0):
        try:
            return float(value)
        except Exception:
            return float(default)

    def q(value):
        return json.dumps(str(value), ensure_ascii=False)

    def mode_code(item):
        raw = str(item.get("feature_mode", item.get("mode", "cut"))).strip().lower()
        aliases = {
            "otwór na wylot": "cut", "otwor na wylot": "cut", "hole": "cut", "wyciecie": "cut", "wycięcie": "cut",
            "wgłębienie / kieszeń": "recess", "wglebienie / kieszen": "recess", "pocket": "recess",
            "element wypukły": "raised", "add": "raised", "boss": "raised",
        }
        return aliases.get(raw, raw if raw in ["cut", "recess", "raised"] else "cut")

    body_cuts, body_adds = [], []
    lid_cut_lines, lid_add_lines = [], []

    def side_transform(wall_name, pos, z, outward=False):
        if wall_name == "front":
            return f"translate([{pos},-round_d/2{' + 0.02' if outward else ' - 0.02'},{z}]) rotate([{90 if outward else -90},0,0])"
        if wall_name == "back":
            return f"translate([{pos},round_d/2{' - 0.02' if outward else ' + 0.02'},{z}]) rotate([{-90 if outward else 90},0,0])"
        if wall_name == "left":
            return f"translate([-round_d/2{' + 0.02' if outward else ' - 0.02'},{pos},{z}]) rotate([0,{-90 if outward else 90},0])"
        return f"translate([round_d/2{' - 0.02' if outward else ' + 0.02'},{pos},{z}]) rotate([0,{90 if outward else -90},0])"

    for item in round_holes:
        fw = max(num(item.get("w", 5), 5), 0.1)
        fh = max(num(item.get("h", fw), fw), 0.1)
        fr = max(num(item.get("radius", 0), 0), 0.0)
        fx = num(item.get("x", 0)); fy = num(item.get("y", 0)); fz = num(item.get("z", 0))
        depth = max(num(item.get("feature_depth", item.get("depth", 1.0)), 1.0), 0.1)
        wall_name = str(item.get("wall", "")).strip().lower()
        mode = mode_code(item)
        rot = num(item.get("rotate", item.get("rotation", 0)), 0)
        # W1745K: także obudowa okrągła zachowuje obrót elementu w jego
        # lokalnej płaszczyźnie ściany. Dla 0° OpenSCAD generuje identyczny profil.
        shape = f"rotate([0,0,{rot}]) round_feature_2d({q(str(item.get('type', 'rect')).lower())}, {fw}, {fh}, {fr});"
        if wall_name in ["lid", "lid_inside"]:
            if mode == "cut":
                lid_cut_lines.append(f"translate([{fx},{fy},-0.2]) linear_extrude(height=surface_th+0.4) {shape}")
            elif mode == "recess":
                if wall_name == "lid_inside":
                    lid_cut_lines.append(f"translate([{fx},{fy},-0.02]) linear_extrude(height=min({depth},surface_th)+0.04) {shape}")
                else:
                    lid_cut_lines.append(f"translate([{fx},{fy},max(surface_th-{depth},0)]) linear_extrude(height=min({depth},surface_th)+0.04) {shape}")
            elif wall_name == "lid_inside":
                lid_add_lines.append(f"translate([{fx},{fy},-{depth}]) linear_extrude(height={depth}) {shape}")
            else:
                lid_add_lines.append(f"translate([{fx},{fy},surface_th]) linear_extrude(height={depth}) {shape}")
        elif wall_name in ["front", "back", "left", "right"]:
            pos = fx if wall_name in ["front", "back"] else fy
            if mode in ["cut", "recess"]:
                cut_depth = "round_wall+2.2" if mode == "cut" else str(depth + 0.04)
                body_cuts.append(f"{side_transform(wall_name, pos, fz, False)} linear_extrude(height={cut_depth}) {shape}")
            else:
                body_adds.append(f"{side_transform(wall_name, pos, fz, True)} linear_extrude(height={depth}) {shape}")

    for item in round_texts:
        content = str(item.get("text", "")).strip()
        if not content:
            continue
        wall_name = str(item.get("wall", "lid")).strip().lower()
        mode = str(item.get("mode", "raised")).strip().lower()
        if mode not in ["raised", "engraved", "cut"]:
            mode = "raised"
        tx = num(item.get("x", 0)); ty = num(item.get("y", 0)); tz = num(item.get("z", 10))
        size = max(num(item.get("size", 6), 6), 0.5)
        depth = max(num(item.get("depth", 0.6), 0.6), 0.1)
        rot = num(item.get("rotate", 0))
        font = q(item.get("font", "Liberation Sans")); align = q(item.get("align", "center"))
        text_shape = f"rotate([0,0,{rot}]) text({q(content)}, size={size}, font={font}, halign={align}, valign=\"center\")"
        if wall_name in ["lid", "lid_inside"]:
            if mode == "raised":
                z_expr = f"-{depth}" if wall_name == "lid_inside" else "surface_th"
                lid_add_lines.append(f"translate([{tx},{ty},{z_expr}]) linear_extrude(height={depth}) {text_shape};")
            elif mode == "cut":
                lid_cut_lines.append(f"translate([{tx},{ty},-0.2]) linear_extrude(height=surface_th+0.4) {text_shape};")
            elif wall_name == "lid_inside":
                lid_cut_lines.append(f"translate([{tx},{ty},-0.02]) linear_extrude(height=min({depth},surface_th)+0.04) {text_shape};")
            else:
                lid_cut_lines.append(f"translate([{tx},{ty},max(surface_th-{depth},0)]) linear_extrude(height=min({depth},surface_th)+0.04) {text_shape};")
        elif wall_name in ["front", "back", "left", "right"]:
            # FIX269L: napis boczny jest rozmieszczany znak po znaku po łuku cylindra.
            # Każda litera ma własną płaszczyznę styczną, więc napis nie jest już
            # płaską tabliczką przyłożoną do boku obudowy.
            pos = tx if wall_name in ["front", "back"] else ty
            base_angle = {"right": 0.0, "back": 90.0, "left": 180.0, "front": -90.0}[wall_name]
            radius = max(d / 2.0, 0.1)

            # Przybliżony odstęp znaków. OpenSCAD nie udostępnia stabilnego pomiaru
            # szerokości tekstu we wszystkich obsługiwanych wersjach, dlatego
            # używamy bezpiecznego kroku zależnego od rozmiaru znaku.
            char_steps = []
            for ch in content:
                char_steps.append(size * (0.36 if ch.isspace() else 0.62))
            total_span = sum(char_steps)
            align_raw = str(item.get("align", "center")).strip().lower()
            if align_raw == "left":
                cursor = 0.0
            elif align_raw == "right":
                cursor = -total_span
            else:
                cursor = -total_span / 2.0

            char_parts = []
            for ch, step in zip(content, char_steps):
                center_offset = cursor + step / 2.0 + pos
                cursor += step
                if ch.isspace():
                    continue
                angle = base_angle + (center_offset / radius) * 57.29577951308232
                if mode == "raised":
                    radial_pos = radius - 0.02
                    extrude_h = depth
                elif mode == "cut":
                    radial_pos = radius - wall - 1.1
                    extrude_h = wall + 2.2
                else:
                    radial_pos = radius - depth
                    extrude_h = depth + 0.04

                # Baza macierzy: lokalne X = styczna do okręgu, lokalne Y = globalne Z,
                # lokalne Z = promień na zewnątrz. Dzięki temu litery są czytelne
                # z zewnątrz i układają się po krzywiźnie.
                a = math.radians(angle)
                txv, tyv = -math.sin(a), math.cos(a)
                rxv, ryv = math.cos(a), math.sin(a)
                px, py = radial_pos * rxv, radial_pos * ryv
                char_shape = (
                    f"multmatrix([[{txv:.9f},0,{rxv:.9f},{px:.6f}],"
                    f"[{tyv:.9f},0,{ryv:.9f},{py:.6f}],"
                    f"[0,1,0,{tz:.6f}],[0,0,0,1]]) "
                    f"linear_extrude(height={extrude_h:.6f}) "
                    f"rotate([0,0,{rot}]) text({q(ch)}, size={size}, font={font}, "
                    f"halign=\"center\", valign=\"center\");"
                )
                char_parts.append(char_shape)

            if char_parts:
                curved_text = "union() {\n            " + "\n            ".join(char_parts) + "\n        }"
                if mode == "raised":
                    body_adds.append(curved_text)
                else:
                    body_cuts.append(curved_text)

    body_cuts_scad = "\n        ".join(body_cuts) if body_cuts else "/* brak wycięć bocznych */"
    body_adds_scad = "\n        ".join(body_adds) if body_adds else "/* brak wypukłości bocznych */"
    lid_cuts_scad = "\n    ".join(lid_cut_lines) if lid_cut_lines else "/* brak wycięć/grawerów LID */"
    lid_adds_scad = "\n    ".join(lid_add_lines) if lid_add_lines else "/* brak wypukłości LID */"

    safe_post_circle_d = round_post_circle_safe_diameter(d, wall, body_post_d, clearance)
    post_circle_d = min(post_circle_d, safe_post_circle_d)
    fn = int(params.get("fn", 96))
    lid_style = str(params.get("round_lid_style", "inner_rim"))
    if lid_style not in ["flat", "inner_rim", "outer_skirt"]:
        lid_style = "inner_rim"

    scad = f'''/* CaseLab 3D FIX272W — pełna obudowa okrągła */
$fn={max(fn,64)};
export_mode="{export_mode}";
round_d={d}; case_h={h}; round_wall={wall}; bottom={bottom};
lid_th={lid_th}; lid_gap={gap}; lid_rim_h={rim_h}; lid_rim_wall={rim_wall}; round_lid_style="{lid_style}";
shell_two_halves={str(two_halves).lower()}; shell_split_z={split_z}; shell_upper_top_th={upper_top_th}; shell_preview_gap={preview_gap};
shell_joint_enabled={str(joint_enabled).lower()}; shell_joint_h={joint_h}; shell_joint_th={joint_th}; shell_joint_clearance={joint_clearance};
shell_snap_enabled={str(snap_enabled).lower()}; shell_snap_d={snap_d}; shell_snap_projection={snap_projection}; shell_snap_clearance={snap_clearance}; shell_snap_lr={str(snap_lr).lower()}; shell_snap_fb={str(snap_fb).lower()};
round_thread_enabled={str(thread_enabled).lower()}; round_thread_pitch={thread_pitch}; round_thread_depth={thread_depth}; round_thread_h={thread_h}; round_thread_clearance={thread_clearance}; round_thread_starts={thread_starts};
body_post_d={body_post_d}; body_post_h={body_post_h}; body_post_hole_d={body_post_hole_d}; screw_head_d={screw_head_d}; clearance={clearance};
body_posts={str(body_posts).lower()}; lid_mount_holes={str(lid_mount_holes).lower()}; round_post_count={post_count}; round_post_circle_d={post_circle_d};
inner_d=max(round_d-2*round_wall,1); lid_outer_d=round_d-2*lid_gap; rim_outer_d=inner_d-2*lid_gap; rim_inner_d=max(rim_outer_d-2*lid_rim_wall,1);
round_thread_male_core_d=max(inner_d-2*(round_thread_depth+round_thread_clearance),1);
round_thread_male_outer_d=round_thread_male_core_d+2*round_thread_depth;
round_thread_female_core_d=round_thread_male_core_d+2*round_thread_clearance;
round_thread_female_outer_d=round_thread_male_outer_d+2*round_thread_clearance;
outer_skirt_outer_d=round_d+2*lid_rim_wall; outer_skirt_inner_d=round_d+2*lid_gap;

module round_feature_2d(shape,w,h,r) {{
 if(shape=="circle") circle(d=w);
 else if(shape=="oval" || shape=="slot") {{
   if(w>=h) hull() {{ translate([-(w-h)/2,0]) circle(d=h); translate([(w-h)/2,0]) circle(d=h); }}
   else hull() {{ translate([0,-(h-w)/2]) circle(d=w); translate([0,(h-w)/2]) circle(d=w); }}
 }}
 else if(shape=="rounded") {{ rr=min(max(r,0),min(w,h)/2-0.01); offset(r=rr) square([max(w-2*rr,0.02),max(h-2*rr,0.02)],center=true); }}
 else if(shape=="hexagon") polygon(points=[[0,h/2],[w/2,h/4],[w/2,-h/4],[0,-h/2],[-w/2,-h/4],[-w/2,h/4]]);
 else if(shape=="diamond") polygon(points=[[0,h/2],[w/2,0],[0,-h/2],[-w/2,0]]);
 else if(shape=="cross") union() {{ square([w,max(h*0.34,0.4)],center=true); square([max(w*0.34,0.4),h],center=true); }}
 else if(shape=="keyhole") union() {{ translate([0,h*0.22]) circle(d=min(w,h*0.58)); translate([0,-h*0.2]) square([max(w*0.38,0.5),h*0.55],center=true); }}
 else square([w,h],center=true);
}}
module round_lid_feature_cuts(surface_th) {{ {lid_cuts_scad} }}
module round_lid_feature_adds(surface_th) {{ {lid_adds_scad} }}
module round_body_shell() {{ difference() {{ cylinder(d=round_d,h=case_h); translate([0,0,bottom]) cylinder(d=inner_d,h=case_h-bottom+0.2); {body_cuts_scad} }} {body_adds_scad} }}
module round_post_at(x,y) {{ translate([x,y,bottom-0.05]) cylinder(d=body_post_d,h=0.1); /* R9.15: wtopienie w dno */ translate([x,y,bottom]) difference() {{ cylinder(d=body_post_d,h=body_post_h); translate([0,0,-0.1]) cylinder(d=body_post_hole_d+clearance,h=body_post_h+0.2); }} }}
module round_posts() {{ if(body_posts) for(i=[0:round_post_count-1]) {{ a=360/round_post_count*i+(round_post_count==4?45:0); round_post_at(cos(a)*round_post_circle_d/2,sin(a)*round_post_circle_d/2); }} }}
module round_body() {{ union() {{ round_body_shell(); round_posts(); }} }}
module round_lid_plate() {{ if(round_lid_style=="outer_skirt") cylinder(d=outer_skirt_outer_d,h=lid_th); else cylinder(d=lid_outer_d,h=lid_th); }}
module round_lid_rim() {{
 if(round_lid_style=="inner_rim") translate([0,0,-lid_rim_h]) difference() {{ cylinder(d=rim_outer_d,h=lid_rim_h); translate([0,0,-0.1]) cylinder(d=rim_inner_d,h=lid_rim_h+0.2); }}
 if(round_lid_style=="outer_skirt") translate([0,0,-lid_rim_h]) difference() {{ cylinder(d=outer_skirt_outer_d,h=lid_rim_h); translate([0,0,-0.1]) cylinder(d=outer_skirt_inner_d,h=lid_rim_h+0.2); }}
}}
module round_lid_mount_cut_at(x,y) {{ translate([x,y,-max(lid_rim_h,body_post_h)-0.1]) cylinder(d=body_post_hole_d+clearance,h=lid_th+max(lid_rim_h,body_post_h)+0.4); translate([x,y,lid_th-1.2]) cylinder(d=screw_head_d+clearance,h=1.5); }}
module round_lid() {{ difference() {{ union() {{ round_lid_plate(); round_lid_rim(); round_lid_feature_adds(lid_th); }} if(lid_mount_holes&&body_posts) for(i=[0:round_post_count-1]) {{ a=360/round_post_count*i+(round_post_count==4?45:0); round_lid_mount_cut_at(cos(a)*round_post_circle_d/2,sin(a)*round_post_circle_d/2); }} round_lid_feature_cuts(lid_th); }} }}
module round_clip(z0,z1) {{ translate([-round_d,-round_d,z0]) cube([2*round_d,2*round_d,max(z1-z0,0.01)]); }}
module round_joint_ring(z0,hh,th,extra=0) {{ od=max(inner_d-2*extra,1); id=max(od-2*(th+extra),0.5); translate([0,0,z0]) difference() {{ cylinder(d=od,h=hh); translate([0,0,-0.1]) cylinder(d=id,h=hh+0.2); }} }}
module round_snap_detents(z0,pockets=false) {{ rr=max(shell_snap_d/2+(pockets?shell_snap_clearance:0),0.1); radial=inner_d/2-shell_joint_th/2; zc=z0+min(max(shell_joint_h*0.55,rr),max(shell_joint_h-0.15,rr)); if(shell_snap_lr) {{ translate([-radial,0,zc]) sphere(r=rr); translate([radial,0,zc]) sphere(r=rr); }} if(shell_snap_fb) {{ translate([0,-radial,zc]) sphere(r=rr); translate([0,radial,zc]) sphere(r=rr); }} }}
/*
  Gwint obudowy okrągłej oparty na bibliotece ISO Alexa Matulicha (maj 2023).
  Profil ma celowo poszerzoną podstawę, która jest zatapiana w szyjce lub
  wycinana w tulei. CaseLab zachowuje własne parametry: skok, głębokość,
  wysokość, luz i liczbę zaczepów.
*/
function round_thread_flatten(l) = [for(a=l) for(b=a) b];

module round_thread_polyhedron_stack(stack) {{
    nz=len(stack);
    np=len(stack[0]);
    facets=concat(
        [[for(j=[0:np-1]) j]],
        [for(i=[0:nz-2]) for(j=[0:np-1])
            let(k1=i*np+j,k4=i*np+((j+1)%np),k2=k1+np,k3=k4+np)
                [k1,k2,k3,k4]],
        [[for(j=[np*nz-1:-1:np*nz-np]) j]]
    );
    polyhedron(round_thread_flatten(stack),facets,convexity=20);
}}

// Profil ISO przeskalowany promieniowo do parametru round_thread_depth.
// W osi Z zachowuje proporcje względem skoku, więc gwint jest czytelny,
// a mała stopa profilu pewnie zagłębia się w materiale bazowym.
function round_thread_profile_iso(pitch=2, internal=false, dia_ref=1, depth=0.8, thread_angle=30) =
let(
    iso_h=5/8*pitch/(2*tan(thread_angle)),
    sx=depth/max(iso_h,0.001),
    halftip=pitch/16,
    slope_pitch=5/16*pitch,
    cor=dia_ref<0 ? iso_h : 0,
    raw=internal ? [
        [0.1*iso_h+cor,-slope_pitch-halftip],
        [cor,-slope_pitch-halftip],
        [cor-iso_h,-halftip],
        [cor-iso_h,halftip],
        [cor,slope_pitch+halftip],
        [0.1*iso_h+cor,slope_pitch+halftip]
    ] : [
        [cor-1.1*iso_h,slope_pitch+halftip],
        [cor-iso_h,slope_pitch+halftip],
        [cor,halftip],
        [cor,-halftip],
        [cor-iso_h,-slope_pitch-halftip],
        [cor-1.1*iso_h,-slope_pitch-halftip]
    ]
) [for(pt=raw) [pt[0]*sx,pt[1]]];

function round_thread_profile3d(profile,diameter,rotation,z)=let(
    cr=cos(rotation),sr=sin(rotation),r=diameter/2
) [for(pt=profile) let(d=r+pt[0]) [d*cr,d*sr,z+pt[1]]];

module round_threads_iso(diameter=10,pitch=2,turns=2,internal=false,ccw=false,dia_ref=1,depth=0.8,starts=1,fn=96) {{
    steps=max(12,ceil(turns*fn));
    astp=(ccw?-360:360)/fn;
    pstp=pitch/fn;
    profile=round_thread_profile_iso(pitch,internal,dia_ref,depth);
    for(st=[0:starts-1])
        rotate([0,0,360/starts*st])
            round_thread_polyhedron_stack([
                for(i=[0:steps])
                    let(a=i*astp,z=i*pstp)
                        round_thread_profile3d(profile,diameter,a,z)
            ]);
}}

module round_thread_neck(z0) {{
    male_major_d=max(inner_d-2*round_thread_clearance,1);
    // Profil zewnętrzny schodzi o depth do korzenia i ma dodatkową stopę 10%.
    // Szyjka wchodzi w profil na 20% głębokości, więc powstaje jedna bryła.
    male_neck_od=max(male_major_d-2*round_thread_depth*0.80,1);
    neck_wall=max(round_wall*0.75,round_thread_depth+0.55);
    male_neck_id=max(male_neck_od-2*neck_wall,0.5);
    turns=round_thread_h/round_thread_pitch;

    // Kołnierz kotwiący łączy szyjkę z cylindryczną ścianą BODY.
    anchor_h=max(1.0,min(round_thread_pitch*0.35,1.8));
    anchor_embed=max(0.45,min(anchor_h*0.45,0.8));
    anchor_od=min(round_d-0.20,inner_d+2*max(0.65,round_wall*0.45));

    union() {{
        translate([0,0,z0-anchor_embed])
            difference() {{
                cylinder(d=anchor_od,h=anchor_h+anchor_embed);
                translate([0,0,-0.1]) cylinder(d=male_neck_id,h=anchor_h+anchor_embed+0.2);
            }}
        translate([0,0,z0])
            difference() {{
                cylinder(d=male_neck_od,h=round_thread_h);
                translate([0,0,-0.1]) cylinder(d=male_neck_id,h=round_thread_h+0.2);
            }}
        translate([0,0,z0])
            round_threads_iso(
                diameter=male_major_d,
                pitch=round_thread_pitch,
                turns=turns,
                internal=false,
                ccw=false,
                dia_ref=1,
                depth=round_thread_depth,
                starts=round_thread_starts,
                fn=max(72,$fn)
            );
    }}
}}

module round_thread_female_sleeve(z0) {{
    male_major_d=max(inner_d-2*round_thread_clearance,1);
    male_root_d=max(male_major_d-2*round_thread_depth,0.5);
    female_minor_d=male_root_d+2*round_thread_clearance;
    sleeve_wall=max(round_wall*0.70,round_thread_depth+round_thread_clearance+0.65);
    sleeve_od=min(round_d-0.20,female_minor_d+2*(round_thread_depth+sleeve_wall));
    translate([0,0,z0])
        difference() {{
            cylinder(d=sleeve_od,h=round_thread_h);
            translate([0,0,-0.1]) cylinder(d=female_minor_d,h=round_thread_h+0.2);
        }}
}}

module round_thread_female_cut(z0) {{
    male_major_d=max(inner_d-2*round_thread_clearance,1);
    male_root_d=max(male_major_d-2*round_thread_depth,0.5);
    female_minor_d=male_root_d+2*round_thread_clearance;
    female_depth=round_thread_depth+round_thread_clearance*0.55;
    turns=round_thread_h/round_thread_pitch;

    // Otwór bazowy odpowiada średnicy wewnętrznej gwintu żeńskiego.
    translate([0,0,z0-0.08])
        cylinder(d=female_minor_d,h=round_thread_h+0.16);

    // Delikatna faza wejściowa ułatwia rozpoczęcie skręcania.
    translate([0,0,z0-0.10])
        cylinder(
            d1=female_minor_d+2*(female_depth+round_thread_clearance),
            d2=female_minor_d,
            h=min(1.0,round_thread_pitch*0.30)
        );

    translate([0,0,z0-0.03])
        round_threads_iso(
            diameter=female_minor_d,
            pitch=round_thread_pitch,
            turns=turns+0.02,
            internal=true,
            ccw=false,
            dia_ref=-1,
            depth=female_depth,
            starts=round_thread_starts,
            fn=max(72,$fn)
        );
}}
module round_half_lower_global() {{ union() {{ intersection() {{ round_body(); round_clip(0,shell_split_z); }} if(round_thread_enabled) round_thread_neck(shell_split_z); else {{ if(shell_joint_enabled) round_joint_ring(shell_split_z,shell_joint_h,shell_joint_th,0); if(shell_joint_enabled&&shell_snap_enabled) round_snap_detents(shell_split_z,false); }} }} }}
module round_half_upper_global() {{ roof_z=case_h-shell_upper_top_th; difference() {{ union() {{ difference() {{ intersection() {{ cylinder(d=round_d,h=case_h); round_clip(shell_split_z,case_h); }} translate([0,0,shell_split_z-0.1]) cylinder(d=inner_d,h=max(roof_z-shell_split_z+0.1,0.1)); {body_cuts_scad} }} intersection() {{ union() {{ {body_adds_scad} }} round_clip(shell_split_z,case_h); }} if(round_thread_enabled) round_thread_female_sleeve(shell_split_z); translate([0,0,roof_z]) round_lid_feature_adds(shell_upper_top_th); }} translate([0,0,roof_z]) round_lid_feature_cuts(shell_upper_top_th); if(round_thread_enabled) round_thread_female_cut(shell_split_z); else {{ if(shell_joint_enabled) round_joint_ring(shell_split_z-0.05,shell_joint_h+shell_joint_clearance+0.10,shell_joint_th,shell_joint_clearance); if(shell_joint_enabled&&shell_snap_enabled) round_snap_detents(shell_split_z,true); }} }} }}
module round_half_lower() {{ round_half_lower_global(); }}
module round_half_upper() {{ translate([0,0,-shell_split_z]) round_half_upper_global(); }}
if(export_mode=="body" || export_mode=="half_lower") {{ if(shell_two_halves) round_half_lower(); else round_body(); }}
if(export_mode=="lid" || export_mode=="half_upper") {{ if(shell_two_halves) round_half_upper(); else round_lid(); }}
if(export_mode=="assembly") {{ if(shell_two_halves) {{ round_half_lower(); translate([0,0,shell_split_z+shell_preview_gap]) round_half_upper(); }} else {{ round_body(); translate([round_d+18,0,0]) round_lid(); }} }}
'''
    return scad




def _prepare_rectangular_feature_scad(params):
    """Odbudowuje otwory/teksty i przygotowuje moduły dodatków SCAD."""
    # W1740B: lista holes/texts jest jedynym źródłem prawdy dla eksportu.
    # W1740A odziedziczyła z W1738G stare pola *_holes_scad, przez co szybki
    # podgląd widział nowy USB-C, ale produkcyjny SCAD/STL mógł go pominąć.
    # Odbudowa odbywa się na samym wejściu generatora, więc obejmuje SCAD,
    # TEST STL, STL, ALL STL oraz ręczne otwarcie w OpenSCAD.
    def _feature_enabled(item):
        # A50: szybki podgląd może przechowywać w holes model ruchomego panelu,
        # ale produkcyjny BODY/FRONT nie może go zespawać z obudową. Do SCAD
        # przechodzą tylko fizyczne otwory montażowe bazy i przepust kabla.
        if bool(item.get("display_assembly_preview_only", False)):
            return False
        value = item.get("enabled", True)
        if isinstance(value, str):
            return value.strip().lower() not in {"0", "false", "nie", "no", "off", ""}
        return bool(value)

    raw_holes = params.get("holes")
    if not isinstance(raw_holes, list):
        raw_holes = params.get("hole_items")
    active_holes = []
    if isinstance(raw_holes, list):
        active_holes = [dict(item) for item in raw_holes if isinstance(item, dict) and _feature_enabled(item)]
        params["holes"] = active_holes
        params["hole_items"] = [dict(item) for item in active_holes]
        params.update(holes_to_scad(active_holes, params))

    # W1746A5: pełny panel scalony należy do dolnego BODY razem z detalami
    # od strony wewnętrznej. A1/A2 miały stały zasięg ownership tylko ~1.2 mm
    # za wewnętrzną powierzchnię ściany. Słupki/gniada panel_back o wysokości
    # 3–5 mm były więc częściowo odcinane od BODY i ich końcówki pozostawały
    # w half_upper jako „wiszące” bryły. Wyznaczamy wymagany zasięg z realnej
    # głębokości aktywnych elementów panelowych i dodajemy zapas CGAL.
    def _integrated_panel_inside_owner_depth(side):
        required = 0.0
        panel_wall = f"panel_{side}"
        plain_wall = side
        for item in active_holes:
            wall = str(item.get("wall") or item.get("side") or item.get("target") or "").strip().lower().replace("-", "_").replace(" ", "_")
            if wall not in {panel_wall, plain_wall}:
                continue
            feature_mode = str(item.get("feature_mode", item.get("mode", "cut")) or "cut").strip().lower()
            feature_mode = {
                "element wypukły": "raised", "wypukły": "raised", "wypukly": "raised",
                "add": "raised", "boss": "raised",
            }.get(feature_mode, feature_mode)
            if feature_mode != "raised":
                continue
            panel_feature_side = str(item.get("panel_feature_side", "outside") or "outside").strip().lower()
            group_role = str(item.get("group_role", "") or "").strip().lower()
            group_name = str(item.get("group_name", "") or "").strip().lower()
            auto_inside = (
                group_role.startswith("tact6_")
                or group_role.startswith("round_switch_")
                or group_role.startswith("perp_pcb_")
                or "tact switch 6x6" in group_name
                or "mikroswitch okrągły" in group_name
            )
            if panel_feature_side != "inside" and not auto_inside:
                continue
            try:
                required = max(required, float(item.get("feature_depth", item.get("depth", 1.0)) or 1.0))
            except (TypeError, ValueError):
                required = max(required, 1.0)
        joint_need = max(
            float(params.get("shell_joint_th", 1.2) or 1.2)
            + float(params.get("shell_joint_clearance", 0.3) or 0.3)
            + 0.8,
            1.2,
        )
        return max(joint_need, required + 0.8)

    params["front_panel_integrated_inside_depth"] = _integrated_panel_inside_owner_depth("front")
    params["back_panel_integrated_inside_depth"] = _integrated_panel_inside_owner_depth("back")

    # W1746B: automatyczne keep-out dla czterech zatrzasków LEFT/RIGHT.
    # Zatrzask jest pomijany tylko wtedy, gdy jego strefa rzeczywiście przecina
    # aktywny otwór/element na tej samej ścianie lub bliski słupek BODY.
    def _cantilever_block_reason(side, y_pos):
        # W1746B kontrakt keep-out był oparty o warunek: wall not in {side, f"{side}_inside"}.
        # W1746B2: ten sam planner co w SMART auto i podglądzie 2D; PCB jest liczone dokładnie w X/Y/Z.
        reasons = cantilever_block_reasons(params, active_holes, side, y_pos)
        return reasons[0] if reasons else ""

    cantilever_collision_notes = []
    for _side in ("left", "right"):
        for _idx in (1, 2):
            _enabled = bool(params.get(f"shell_cantilever_{_side}_{_idx}_enabled", True))
            _y = float(params.get(f"shell_cantilever_{_side}_y{_idx}", -20.0 if _idx == 1 else 20.0) or 0.0)
            _reason = _cantilever_block_reason(_side, _y) if _enabled else "wyłączony"
            _active = _enabled and not _reason
            params[f"shell_cantilever_{_side}_{_idx}_active"] = _active
            if _enabled and _reason:
                cantilever_collision_notes.append(f"{_side.upper()} {_idx}: {_reason}")
    params["shell_cantilever_collision_notes"] = cantilever_collision_notes

    raw_texts = merge_text_aliases(params)
    if isinstance(raw_texts, list):
        active_texts = [dict(item) for item in raw_texts if isinstance(item, dict) and _feature_enabled(item)]
        params["texts"] = active_texts
        params["text_items"] = [dict(item) for item in active_texts]
        params.update(texts_to_scad(active_texts, params))

    for _scad_key in [
        "body_holes_scad", "body_final_cuts_scad", "lid_holes_scad", "body_raised_scad", "lid_raised_scad",
        "front_panel_holes_scad", "back_panel_holes_scad", "panel_seam_hole_cuts_scad",
        "integrated_panel_final_cuts_scad",
        "front_panel_raised_scad", "back_panel_raised_scad",
        "body_text_cut_scad", "body_text_raised_scad", "lid_text_cut_scad", "lid_text_raised_scad",
        "front_panel_text_cut_scad", "front_panel_text_raised_scad",
        "back_panel_text_cut_scad", "back_panel_text_raised_scad",
        "bottom_text_raised_scad",
    ]:
        params.setdefault(_scad_key, "// brak")

    holes_json_comment = json.dumps(params.get("holes", []), indent=2, ensure_ascii=False)
    # W1746B3J: jedna definicja wkładek zasila podgląd assembly, cache dokładny
    # oraz osobny wydruk light-pipe. Otwór i wkładka pozostają zsynchronizowane.
    lightpipe_modules_scad = make_project_lightpipe_scad(params)
    # A50: osobne części ruchomego ekranu korzystają z tych samych parametrów
    # co UI, zapis projektu i komplet ALL STL.
    tilting_display_modules_scad = make_tilting_display_print_scad(params)
    return holes_json_comment, lightpipe_modules_scad, tilting_display_modules_scad

def _render_rectangular_common_scad(params, export_mode, holes_json_comment):
    """Renderuje wspólny preamble i moduły bazowe prostokątnej obudowy."""
    return f"""
/*
================================================================================
 CaseLab 3D v0.2 FIX272W — WYGENEROWANY MODEL OBUDOWY
================================================================================

 Ten plik można otworzyć w OpenSCAD.

 Najważniejsze skróty w OpenSCAD:
 - F5  = szybki podgląd
 - F6  = pełne renderowanie przed eksportem STL
 - File -> Export -> Export as STL = zapis STL

 UWAGA:
 To jest model techniczny, parametryczny. Najpierw drukuj próbkę lub fragment,
 szczególnie gdy obudowa ma pasować pod konkretną płytkę PCB, wyświetlacz,
 USB-C, RJ45, SMA albo baterię.

================================================================================
 CO MOŻNA ZMIENIĆ W TYM PLIKU
================================================================================

 case_w      - szerokość zewnętrzna obudowy w osi X
 case_l      - długość zewnętrzna obudowy w osi Y
 case_h      - wysokość dolnej części obudowy w osi Z

 wall_front  - grubość przedniej ściany
 wall_back   - grubość tylnej ściany
 wall_left   - grubość lewej ściany
 wall_right  - grubość prawej ściany
 bottom      - grubość dna
 lid_th      - grubość pokrywy

 corner_style - styl narożników obudowy: round / chamfer / sharp
 corner_r     - promień zaokrąglenia albo wielkość skosu narożników
 clearance    - luz drukarski dodawany głównie do otworów

 screw_hole_d - średnica otworu pod śrubę
 screw_head_d - średnica pogłębienia pod łeb śruby
 post_d       - średnica słupka
 post_h       - wysokość słupka
 post_offset  - odsunięcie słupków od narożników

 lid_style    - typ pokrywki: flat / inner_rim / outer_skirt
 lid_gap      - luz/tolerancja pokrywki
 lid_rim_h    - wysokość rantu od spodu pokrywki
 lid_rim_wall - grubość ściany rantu
 lid_rim_inset- wsunięcie rantu od krawędzi pokrywki

 export_mode:
 - "assembly" = konfigurowalny podgląd całości z zakładki Podgląd
 - "body"     = sama dolna część
 - "lid"      = sama pokrywa
 - "lightpipe" / "lightpipe_clear" = przezroczyste LIGHTPIPE_CLEAR
 - "lightpipe_holder" = czarne LED_HOLDER_BLACK
 - "lightpipe_pair" = oba zestawy ułożone osobno do druku

================================================================================
 OTWORY
================================================================================

 Otwory są generowane z programu Python, ale poniżej masz ich listę informacyjną.
 Typ otworu:
 - rect    = zwykły prostokąt
 - rounded = prostokąt z zaokrąglonymi narożnikami, dobry np. dla USB-C
 - circle  = otwór okrągły; średnica = Szer.
 - oval    = otwór owalny/elipsa; Szer. x Wys./Dł.
 - slot    = fasolka; Szer. x Wys./Dł.
 Dla ścian:
 - front = przód, ściana przy Y ujemnym
 - back  = tył, ściana przy Y dodatnim
 - left  = lewa ściana, X ujemny
 - right = prawa ściana, X dodatni
 - lid   = pokrywa, otwór od góry

 Lista otworów / wgłębień / wypukłości z projektu:
 {holes_json_comment}

================================================================================
*/

// W1745O4: pełne fn projektu pozostaje źródłem jakości wydruku.
// Tylko plik roboczego assembly może dostać jawny cap z UI eksportu.
// Wszystkie SCAD-y generowane do STL przez CaseLab przekazują cap=0.
requested_fn = {int(params["fn"])};
assembly_f6_fn_cap = {int(params.get("_assembly_f6_fn_cap", 0) or 0)};
assembly_f6_wallpaper_count = {int(params.get("_assembly_f6_wallpaper_count", 0) or 0)};
$fn = $preview
    ? min(requested_fn, 24)
    : ((assembly_f6_fn_cap > 0) ? min(requested_fn, assembly_f6_fn_cap) : requested_fn);

// -------------------- PARAMETRY GŁÓWNE --------------------
case_w = {params["case_w"]};
case_l = {params["case_l"]};
case_h = {params["case_h"]};

// FIX266E: rzeczywisty tryb dwóch poziomych połówek w OpenSCAD.
shell_construction_mode = "{params["shell_construction_mode"]}";
shell_two_halves = shell_construction_mode == "2 połówki poziome";
shell_split_z = min(max({params["shell_split_z"]}, 0.01), case_h - 0.01);
shell_upper_h = max(case_h - shell_split_z, 0.01);
shell_upper_top_th = {params["shell_upper_top_th"]};
shell_preview_gap = {params["shell_preview_gap"]};
// FIX270W: ustawienia widoku assembly, w tym osadzenie paneli w obudowie. Nie wpływają na osobne eksporty STL.
scad_preview_layout = "{params.get("scad_preview_layout", "Pionowo — jedna nad drugą")}";
scad_preview_lid_orientation = "{params.get("scad_preview_lid_orientation", "Montażowa")}";
scad_preview_style = "{params.get("scad_preview_style", "Techniczny kolorowy")}";
scad_preview_show_body = {1 if params.get("scad_preview_show_body", True) else 0};
scad_preview_show_lid = {1 if params.get("scad_preview_show_lid", True) else 0};
scad_preview_show_pcb = {1 if params.get("scad_preview_show_pcb", True) else 0};
scad_preview_show_panels = {1 if params.get("scad_preview_show_panels", False) else 0};
scad_preview_panels_mode = "{params.get("scad_preview_panels_mode", "Osadzone w obudowie")}";
scad_preview_show_display_clamp = {1 if params.get("scad_preview_show_display_clamp", True) else 0};
scad_preview_show_battery_cover = {1 if params.get("scad_preview_show_battery_cover", True) else 0};
scad_preview_show_lightpipe = {1 if params.get("scad_preview_show_lightpipe", True) else 0};

// FIX267: pióro/rowek ustalające obie połówki na linii podziału.
shell_joint_enabled = {1 if params["shell_joint_enabled"] else 0};
shell_joint_h = {params["shell_joint_h"]};
shell_joint_th = {params["shell_joint_th"]};
shell_joint_clearance = {params["shell_joint_clearance"]};
audit_tight_case = {1 if params.get("audit_tight_case", True) else 0};

// FIX267B: punktowe zatrzaski „klik” z automatycznym omijaniem paneli FRONT/BACK.
shell_snap_enabled = {1 if params["shell_snap_enabled"] else 0};
shell_snap_ridge_enabled = {1 if params.get("shell_snap_ridge_enabled", False) else 0};
shell_snap_d = {params["shell_snap_d"]};
shell_snap_projection = {params["shell_snap_projection"]};
shell_snap_clearance = {params["shell_snap_clearance"]};
// W1746B3X: niezależna głębokość nieprzelotowego gniazda progu RIDGE.
shell_snap_socket_depth = {params.get("shell_snap_socket_depth", params["shell_snap_projection"] + 0.05)};
// W1746B3Y: dodatnia wartość przesuwa kieszenie RIDGE górnego LID do środka.
// Kompensuje różnicę wymiaru realnego wydruku bez zmiany progów BODY.
shell_snap_socket_inset = {params.get("shell_snap_socket_inset", 0.0)};
shell_snap_lr = {1 if params["shell_snap_lr"] else 0};
shell_snap_fb = {1 if params["shell_snap_fb"] else 0};

// W1746B: sprężyste zatrzaski wspornikowe BODY/LID.
shell_cantilever_enabled = {1 if params.get("shell_cantilever_enabled", False) else 0};
shell_cantilever_outward = {1 if params.get("shell_cantilever_outward", True) else 0};
shell_cantilever_old_body_compat = {1 if params.get("shell_cantilever_old_body_compat", False) else 0};
shell_cantilever_w = {params.get("shell_cantilever_w", 6.0)};
shell_cantilever_t = {params.get("shell_cantilever_t", 1.2)};
shell_cantilever_len = {params.get("shell_cantilever_len", 12.0)};
shell_cantilever_hook = {params.get("shell_cantilever_hook", 0.8)};
shell_cantilever_hook_h = {params.get("shell_cantilever_hook_h", 1.2)};
shell_cantilever_clearance = {params.get("shell_cantilever_clearance", 0.25)};
shell_cantilever_anchor = {params.get("shell_cantilever_anchor", 2.0)};
shell_cantilever_keepout = {params.get("shell_cantilever_keepout", 1.0)};
shell_cantilever_left_y1 = {params.get("shell_cantilever_left_y1", -20.0)};
shell_cantilever_left_y2 = {params.get("shell_cantilever_left_y2", 20.0)};
shell_cantilever_right_y1 = {params.get("shell_cantilever_right_y1", -20.0)};
shell_cantilever_right_y2 = {params.get("shell_cantilever_right_y2", 20.0)};
shell_cantilever_left_1_active = {1 if params.get("shell_cantilever_left_1_active", params.get("shell_cantilever_left_1_enabled", True)) else 0};
shell_cantilever_left_2_active = {1 if params.get("shell_cantilever_left_2_active", params.get("shell_cantilever_left_2_enabled", True)) else 0};
shell_cantilever_right_1_active = {1 if params.get("shell_cantilever_right_1_active", params.get("shell_cantilever_right_1_enabled", True)) else 0};
shell_cantilever_right_2_active = {1 if params.get("shell_cantilever_right_2_active", params.get("shell_cantilever_right_2_enabled", True)) else 0};
// Keep-out: {json.dumps(params.get("shell_cantilever_collision_notes", []), ensure_ascii=False)}

wall_front = {params["wall_front"]};
wall_back = {params["wall_back"]};
wall_left = {params["wall_left"]};
wall_right = {params["wall_right"]};

bottom = {params["bottom"]};
lid_th = {params["lid_th"]};

corner_style = "{params["corner_style"]}";
corner_r = {params["corner_r"]};
clearance = {params["clearance"]};

max_wall = max(wall_front, wall_back, wall_left, wall_right);
inner_w = case_w - wall_left - wall_right;
inner_l = case_l - wall_front - wall_back;
inner_x = (wall_left - wall_right) / 2;
inner_y = (wall_front - wall_back) / 2;

// -------------------- ŚRUBY I SŁUPKI --------------------
screw_hole_d = {params["screw_hole_d"]};
screw_head_d = {params["screw_head_d"]};
post_d = {params["post_d"]};
post_h = {params["post_h"]};
post_offset = {params["post_offset"]};
body_post_d = {params["body_post_d"]};
body_post_h = {params["body_post_h"]};
body_post_hole_d = {params["body_post_hole_d"]};
post_fl_slot_enabled = {str(params["post_fl_mode"] == "ze szczeliną PCB").lower()};
post_fr_slot_enabled = {str(params["post_fr_mode"] == "ze szczeliną PCB").lower()};
post_bl_slot_enabled = {str(params["post_bl_mode"] == "ze szczeliną PCB").lower()};
post_br_slot_enabled = {str(params["post_br_mode"] == "ze szczeliną PCB").lower()};
post_fl_clip_enabled = {str(params["post_fl_mode"] in ["z otworem + tylna podpora", "z otworem + wycięcie PCB", "z otworem + zatrzask PCB"]).lower()};
post_fr_clip_enabled = {str(params["post_fr_mode"] in ["z otworem + tylna podpora", "z otworem + wycięcie PCB", "z otworem + zatrzask PCB"]).lower()};
post_bl_clip_enabled = {str(params["post_bl_mode"] in ["z otworem + tylna podpora", "z otworem + wycięcie PCB", "z otworem + zatrzask PCB"]).lower()};
post_br_clip_enabled = {str(params["post_br_mode"] in ["z otworem + tylna podpora", "z otworem + wycięcie PCB", "z otworem + zatrzask PCB"]).lower()};
post_fl_solid_enabled = {str(params["post_fl_mode"] in ["pełne bez otworu", "ze szczeliną PCB"]).lower()};
post_fr_solid_enabled = {str(params["post_fr_mode"] in ["pełne bez otworu", "ze szczeliną PCB"]).lower()};
post_bl_solid_enabled = {str(params["post_bl_mode"] in ["pełne bez otworu", "ze szczeliną PCB"]).lower()};
post_br_solid_enabled = {str(params["post_br_mode"] in ["pełne bez otworu", "ze szczeliną PCB"]).lower()};
body_post_slot_w = {params["body_post_slot_w"]};
body_post_slot_h = {params["body_post_slot_h"]};
body_post_slot_depth = {params["body_post_slot_depth"]};
body_post_slot_wall = {params["body_post_slot_wall"]};
// FIX262A: komplet parametrów referencyjnego podglądu PCB.
pcb_board_enabled = {str(bool(params.get("pcb_board_enabled", False))).lower()};
pcb_board_x = {params.get("pcb_board_x", 0.0)};
pcb_board_y = {params.get("pcb_board_y", 0.0)};
pcb_board_z = {params.get("pcb_board_z", 0.0)};
pcb_board_w = {params.get("pcb_board_w", 50.0)};
pcb_board_l = {params.get("pcb_board_l", 80.0)};
pcb_board_th = {params["pcb_board_th"]};
pcb_components_bottom_h = {params.get("pcb_components_bottom_h", 0.0)};
pcb_components_top_h = {params.get("pcb_components_top_h", 0.0)};
pcb_zone_top_enabled = {str(bool(params.get("pcb_zone_top_enabled", True))).lower()};
pcb_zone_top_h = {params.get("pcb_zone_top_h", 10.0)};
pcb_zone_top_margin = {params.get("pcb_zone_top_margin", 1.0)};
battery_lipo_enabled = {str(bool(params.get("battery_lipo_enabled", False))).lower()};
battery_lipo_x = {params.get("battery_lipo_x", 0)};
battery_lipo_y = {params.get("battery_lipo_y", 0)};
battery_lipo_w = {params.get("battery_lipo_w", 35)};
battery_lipo_l = {params.get("battery_lipo_l", 50)};
battery_lipo_h = {params.get("battery_lipo_h", 6)};
battery_lipo_clearance = {params.get("battery_lipo_clearance", 0.8)};
battery_lipo_tray_enabled = {str(bool(params.get("battery_lipo_tray_enabled", True))).lower()};
battery_lipo_tray_wall = {params.get("battery_lipo_tray_wall", 1.2)};
battery_lipo_tray_h = {params.get("battery_lipo_tray_h", 1.2)};

battery_lipo_tray_gap = {params.get("battery_lipo_tray_gap", 0.6)};
battery_lipo_tray_end_stops = {str(bool(params.get("battery_lipo_tray_end_stops", True))).lower()};
battery_lipo_wire_channel = {str(bool(params.get("battery_lipo_wire_channel", False))).lower()};
battery_lipo_wire_channel_w = {params.get("battery_lipo_wire_channel_w", 6.0)};
battery_lipo_wire_channel_l = {params.get("battery_lipo_wire_channel_l", 12.0)};
battery_lipo_wire_front = {str(str(params.get("battery_lipo_wire_channel_side", "BACK")).strip().upper() in ["FRONT", "PRZÓD", "PRZOD", "F"]).lower()};
battery_lipo_wire_back = {str(str(params.get("battery_lipo_wire_channel_side", "BACK")).strip().upper() in ["BACK", "TYŁ", "TYL", "B"]).lower()};
battery_lipo_wire_left = {str(str(params.get("battery_lipo_wire_channel_side", "BACK")).strip().upper() in ["LEFT", "LEWA", "L"]).lower()};
battery_lipo_wire_right = {str(str(params.get("battery_lipo_wire_channel_side", "BACK")).strip().upper() in ["RIGHT", "PRAWA", "P"]).lower()};
battery_lipo_top_clips_enabled = {str(bool(params.get("battery_lipo_top_clips_enabled", False))).lower()};
battery_lipo_top_clip_w = {params.get("battery_lipo_top_clip_w", 6.0)};
battery_lipo_top_clip_d = {params.get("battery_lipo_top_clip_d", 4.0)};
battery_lipo_top_clip_th = {params.get("battery_lipo_top_clip_th", 0.8)};
battery_lipo_top_clip_z_gap = {params.get("battery_lipo_top_clip_z_gap", 0.4)};
battery_lipo_hatch_enabled = {str(bool(params.get("battery_lipo_hatch_enabled", False))).lower()};
battery_lipo_hatch_margin = {params.get("battery_lipo_hatch_margin", 3.0)};
battery_lipo_hatch_cover_th = {params.get("battery_lipo_hatch_cover_th", 1.2)};
battery_lipo_hatch_lip_h = {params.get("battery_lipo_hatch_lip_h", 0.8)};
battery_lipo_hatch_lip_gap = {params.get("battery_lipo_hatch_lip_gap", 0.25)};
battery_lipo_hatch_screw_enabled = {str(bool(params.get("battery_lipo_hatch_screw_enabled", True))).lower()};
battery_lipo_hatch_screw_d = {params.get("battery_lipo_hatch_screw_d", 2.2)};
battery_lipo_print_membrane_enabled = {str(bool(params.get("battery_lipo_print_membrane_enabled", False))).lower()};
battery_lipo_print_membrane_th = {params.get("battery_lipo_print_membrane_th", 0.2)};
battery_lipo_pocket_enabled = {str(bool(params.get("battery_lipo_pocket_enabled", False))).lower()};
battery_lipo_pocket_wall = {params.get("battery_lipo_pocket_wall", 3.0)};
battery_lipo_pocket_h = {params.get("battery_lipo_pocket_h", 8.0)};
battery_lipo_pocket_gap = {params.get("battery_lipo_pocket_gap", 0.6)};
battery_lipo_pocket_wire_holes = {str(bool(params.get("battery_lipo_pocket_wire_holes", False))).lower()};
battery_lipo_pocket_wire_hole_d = {params.get("battery_lipo_pocket_wire_hole_d", 2.2)};
battery_lipo_pocket_wire_hole_spacing = {params.get("battery_lipo_pocket_wire_hole_spacing", 6.0)};
// FIX259G: otwory przewodów wnęki tylko LEFT/RIGHT.
// FRONT/BACK są zarezerwowane dla słupków/śrub klapki.
battery_lipo_pocket_wire_front = false;
battery_lipo_pocket_wire_back = false;
battery_lipo_pocket_wire_left = {str(str(params.get("battery_lipo_pocket_wire_hole_side", "LEFT")).strip().upper() not in ["RIGHT", "PRAWA", "P"]).lower()};
battery_lipo_pocket_wire_right = {str(str(params.get("battery_lipo_pocket_wire_hole_side", "LEFT")).strip().upper() in ["RIGHT", "PRAWA", "P"]).lower()};
pcb_clip_clearance = {params["pcb_clip_clearance"]};
pcb_clip_lip_len = {params["pcb_clip_lip_len"]};
pcb_clip_lip_th = {params["pcb_clip_lip_th"]};
pcb_clip_lip_w = {params["pcb_clip_lip_w"]};
lid_post_d = {params["lid_post_d"]};
lid_post_h = {params["lid_post_h"]};
lid_post_hole_d = {params["lid_post_hole_d"]};
lid_post_fl_x = {params["lid_post_fl_x"]}; lid_post_fl_y = {params["lid_post_fl_y"]};
lid_post_fr_x = {params["lid_post_fr_x"]}; lid_post_fr_y = {params["lid_post_fr_y"]};
lid_post_bl_x = {params["lid_post_bl_x"]}; lid_post_bl_y = {params["lid_post_bl_y"]};
lid_post_br_x = {params["lid_post_br_x"]}; lid_post_br_y = {params["lid_post_br_y"]};
lid_hole_fl_x = {params["lid_hole_fl_x"]}; lid_hole_fl_y = {params["lid_hole_fl_y"]};
lid_hole_fr_x = {params["lid_hole_fr_x"]}; lid_hole_fr_y = {params["lid_hole_fr_y"]};
lid_hole_bl_x = {params["lid_hole_bl_x"]}; lid_hole_bl_y = {params["lid_hole_bl_y"]};
lid_hole_br_x = {params["lid_hole_br_x"]}; lid_hole_br_y = {params["lid_hole_br_y"]};
post_manual = {str(params["post_position_mode"] == "ręczne XY").lower()};
post_enabled_fl = {str(params["post_enabled_fl"]).lower()};
post_enabled_fr = {str(params["post_enabled_fr"]).lower()};
post_enabled_bl = {str(params["post_enabled_bl"]).lower()};
post_enabled_br = {str(params["post_enabled_br"]).lower()};
post_fl_x = {params["post_fl_x"]};
post_fl_y = {params["post_fl_y"]};
post_fr_x = {params["post_fr_x"]};
post_fr_y = {params["post_fr_y"]};
post_bl_x = {params["post_bl_x"]};
post_bl_y = {params["post_bl_y"]};
post_br_x = {params["post_br_x"]};
post_br_y = {params["post_br_y"]};

// -------------------- POKRYWA --------------------
lid_style = "{params["lid_style"]}";
lid_gap = {params["lid_gap"]};
lid_rim_h = {params["lid_rim_h"]};
lid_rim_wall = {params["lid_rim_wall"]};
lid_rim_inset = {params["lid_rim_inset"]};

lid_mount_holes = {str(params["lid_mount_holes"]).lower()};
lid_posts = {str(params["lid_posts"]).lower()};
lid_snaps = {str(params["lid_snaps"]).lower()};
lid_snap_w = {params["lid_snap_w"]};
lid_snap_d = {params["lid_snap_d"]};
lid_snap_h = {params["lid_snap_h"]};
lid_top_edge = {params["lid_top_edge"]};

lid_display_enabled = {str(params["lid_display_enabled"]).lower()};
lid_display_x = {params["lid_display_x"]};
lid_display_y = {params["lid_display_y"]};
lid_display_frame_x = {params["lid_display_frame_x"]};
lid_display_frame_y = {params["lid_display_frame_y"]};
lid_display_posts_x = {params["lid_display_posts_x"]};
lid_display_posts_y = {params["lid_display_posts_y"]};
lid_display_window_w = {params["lid_display_window_w"]};
lid_display_window_h = {params["lid_display_window_h"]};
lid_display_pocket_w = {params["lid_display_pocket_w"]};
lid_display_pocket_h = {params["lid_display_pocket_h"]};
lid_display_pocket_depth = {params["lid_display_pocket_depth"]};
lid_display_frame_wall = {params["lid_display_frame_wall"]};
lid_display_post_d = {params["lid_display_post_d"]};
lid_display_screw_d = {params["lid_display_screw_d"]};
lid_display_post_h = {params["lid_display_post_h"]};
lid_display_screw_spacing_x = {params["lid_display_screw_spacing_x"]};
lid_display_screw_spacing_y = {params["lid_display_screw_spacing_y"]};
lid_display_posts_enabled = {str(params["lid_display_posts_enabled"]).lower()};

lid_display_clamp_enabled = {str(params["lid_display_clamp_enabled"]).lower()};
lid_display_clamp_full = {str(params["lid_display_clamp_mode"] == "osłona pełna").lower()};
lid_display_clamp_w = {params["lid_display_clamp_w"]};
lid_display_clamp_h = {params["lid_display_clamp_h"]};
lid_display_clamp_th = {params["lid_display_clamp_th"]};
lid_display_clamp_window_w = {params["lid_display_clamp_window_w"]};
lid_display_clamp_window_h = {params["lid_display_clamp_window_h"]};
lid_display_clamp_corner_r = {params["lid_display_clamp_corner_r"]};
lid_display_clamp_hole_d = {params["lid_display_clamp_hole_d"]};
lid_display_clamp_offset_z = {params["lid_display_clamp_offset_z"]};

// FIX278M — osobna ozdobna ramka na górę LID.
lid_display_bezel_enabled = {str(params["lid_display_bezel_enabled"]).lower()};
lid_display_bezel_x = {params["lid_display_bezel_x"]};
lid_display_bezel_y = {params["lid_display_bezel_y"]};
lid_display_bezel_outer_w = {params["lid_display_bezel_outer_w"]};
lid_display_bezel_outer_h = {params["lid_display_bezel_outer_h"]};
lid_display_bezel_window_w = {params["lid_display_bezel_window_w"]};
lid_display_bezel_window_h = {params["lid_display_bezel_window_h"]};
lid_display_bezel_th = {params["lid_display_bezel_th"]};
lid_display_bezel_corner_r = {params["lid_display_bezel_corner_r"]};
lid_display_bezel_rim_enabled = {str(params["lid_display_bezel_rim_enabled"]).lower()};
lid_display_bezel_rim_w = {params["lid_display_bezel_rim_w"]};
lid_display_bezel_rim_h = {params["lid_display_bezel_rim_h"]};
lid_display_bezel_fit_clearance = {params["lid_display_bezel_fit_clearance"]};
lid_display_bezel_insert_depth = {params["lid_display_bezel_insert_depth"]};
lid_display_bezel_insert_wall = {params["lid_display_bezel_insert_wall"]};
lid_display_bezel_lock_enabled = {str(params["lid_display_bezel_lock_enabled"]).lower()};
lid_display_bezel_lock_size = {params["lid_display_bezel_lock_size"]};
lid_display_bezel_lock_h = {params["lid_display_bezel_lock_h"]};
lid_display_bezel_lock_inside_shift = {params["lid_display_bezel_lock_inside_shift"]};
lid_display_bezel_fit_test_length = {params["lid_display_bezel_fit_test_length"]};

body_posts = {str(params["body_posts"]).lower()};
body_snap_receivers = {str(params["body_snap_receivers"]).lower()};
body_snap_clearance = {params["body_snap_clearance"]};

internal_dividers_enabled = {str(params["internal_dividers_enabled"]).lower()};
internal_dividers_x = {int(params["internal_dividers_x"])};
internal_dividers_y = {int(params["internal_dividers_y"])};
internal_divider_th = {params["internal_divider_th"]};
internal_divider_h = {params["internal_divider_h"]};
internal_divider_floor = {params["internal_divider_floor"]};
internal_divider_margin = {params["internal_divider_margin"]};

pcb_edge_holder_enabled = {str(params["pcb_edge_holder_enabled"]).lower()};
pcb_edge_holder_side = "{params["pcb_edge_holder_side"]}";
pcb_edge_holder_1_x = {params["pcb_edge_holder_1_x"]};
pcb_edge_holder_1_y = {params["pcb_edge_holder_1_y"]};
pcb_edge_holder_1_z = {params["pcb_edge_holder_1_z"]};
pcb_edge_holder_2_enabled = {str(params["pcb_edge_holder_2_enabled"]).lower()};
pcb_edge_holder_2_x = {params["pcb_edge_holder_2_x"]};
pcb_edge_holder_2_y = {params["pcb_edge_holder_2_y"]};
pcb_edge_holder_2_z = {params["pcb_edge_holder_2_z"]};
pcb_edge_holder_len = {params["pcb_edge_holder_len"]};
pcb_edge_holder_depth = {params["pcb_edge_holder_depth"]};
pcb_edge_holder_slot_h = {params["pcb_edge_holder_slot_h"]};
pcb_edge_holder_wall = {params["pcb_edge_holder_wall"]};
pcb_edge_holder_lip = {params["pcb_edge_holder_lip"]};

front_panel_enabled = {str(params["front_panel_enabled"]).lower()};
back_panel_enabled = {str(params["back_panel_enabled"]).lower()};
front_panel_slide_top = {str(params["front_panel_mount"] == "wsuwany od góry").lower()};
back_panel_slide_top = {str(params["back_panel_mount"] == "wsuwany od góry").lower()};
front_panel_inside = {str(params["front_panel_mount"] == "wpuszczany od środka").lower()};
back_panel_inside = {str(params["back_panel_mount"] == "wpuszczany od środka").lower()};
front_panel_integrated = {str(params["front_panel_mount"] == "scalony — udawany panel w ścianie").lower()};
back_panel_integrated = {str(params["back_panel_mount"] == "scalony — udawany panel w ścianie").lower()};
front_panel_from_front = front_panel_enabled && !front_panel_slide_top && !front_panel_inside && !front_panel_integrated;
back_panel_from_front = back_panel_enabled && !back_panel_slide_top && !back_panel_inside && !back_panel_integrated;
front_panel_copy_holes = {str(params["front_panel_copy_holes"]).lower()};
back_panel_copy_holes = {str(params["back_panel_copy_holes"]).lower()};
front_panel_w = {params["front_panel_w"]};
front_panel_h = {params["front_panel_h"]};
front_panel_z = {params["front_panel_z"]};
front_panel_x = {params["front_panel_x"]};
front_slide_pocket_w = {params["front_slide_pocket_w"]};
front_slide_pocket_h = {params["front_slide_pocket_h"]};
front_slide_rail_w = {params["front_slide_rail_w"]};
front_slide_rail_d = {params["front_slide_rail_d"]};
front_slide_left_rail = {str(params["front_slide_left_rail"]).lower()};
front_slide_right_rail = {str(params["front_slide_right_rail"]).lower()};
front_slide_left_rail_w = {params["front_slide_left_rail_w"]};
front_slide_right_rail_w = {params["front_slide_right_rail_w"]};
front_slide_left_rail_d = {params["front_slide_left_rail_d"]};
front_slide_right_rail_d = {params["front_slide_right_rail_d"]};
front_slide_pocket_x = {params["front_slide_pocket_x"]};
front_slide_pocket_z = {params["front_slide_pocket_z"]};
front_slide_bottom_stop = {str(params["front_slide_bottom_stop"]).lower()};
front_slide_stop_w = {params["front_slide_stop_w"]};
front_slide_stop_x = {params["front_slide_stop_x"]};
front_slide_stop_z_offset = {params["front_slide_stop_z_offset"]};
front_slide_stop_h = {params["front_slide_stop_h"]};
front_slide_stop_d = {params["front_slide_stop_d"]};
back_panel_w = {params["back_panel_w"]};
back_panel_h = {params["back_panel_h"]};
back_panel_z = {params["back_panel_z"]};
back_panel_x = {params["back_panel_x"]};
back_slide_pocket_w = {params["back_slide_pocket_w"]};
back_slide_pocket_h = {params["back_slide_pocket_h"]};
back_slide_rail_w = {params["back_slide_rail_w"]};
back_slide_rail_d = {params["back_slide_rail_d"]};
back_slide_left_rail = {str(params["back_slide_left_rail"]).lower()};
back_slide_right_rail = {str(params["back_slide_right_rail"]).lower()};
back_slide_left_rail_w = {params["back_slide_left_rail_w"]};
back_slide_right_rail_w = {params["back_slide_right_rail_w"]};
back_slide_left_rail_d = {params["back_slide_left_rail_d"]};
back_slide_right_rail_d = {params["back_slide_right_rail_d"]};
back_slide_pocket_x = {params["back_slide_pocket_x"]};
back_slide_pocket_z = {params["back_slide_pocket_z"]};
back_slide_bottom_stop = {str(params["back_slide_bottom_stop"]).lower()};
back_slide_stop_w = {params["back_slide_stop_w"]};
back_slide_stop_x = {params["back_slide_stop_x"]};
back_slide_stop_z_offset = {params["back_slide_stop_z_offset"]};
back_slide_stop_h = {params["back_slide_stop_h"]};
back_slide_stop_d = {params["back_slide_stop_d"]};
panel_th = {params["panel_th"]};
panel_recess_depth = {params["panel_recess_depth"]};
panel_recess_sink_extra = {params.get("panel_recess_sink_extra", 0.15)};
panel_press_tabs_enabled = {str(float(params.get("panel_press_tab_count", 4) or 0) > 0).lower()};
panel_press_tab_count = {params.get("panel_press_tab_count", 4)};
panel_press_tab_w = {params.get("panel_press_tab_w", 2.4)};
panel_press_tab_h = {params.get("panel_press_tab_h", 2.4)};
panel_press_tab_depth = {params.get("panel_press_tab_depth", 1.2)};
panel_press_tab_clearance = {params.get("panel_press_tab_clearance", 0.25)};
panel_clearance = {params["panel_clearance"]};
panel_pocket_clearance = {params["panel_pocket_clearance"]};
panel_corner_r = {params["panel_corner_r"]};
panel_body_cut_margin = {params["panel_body_cut_margin"]};
panel_recess_keep_wall = {params["panel_recess_keep_wall"]};
panel_recess_frame_min = {params["panel_recess_frame_min"]};
panel_fake_inset = {params.get("panel_fake_inset", 0.15)};
panel_fake_seam_w = {params.get("panel_fake_seam_w", 0.8)};
panel_fake_seam_depth = {params.get("panel_fake_seam_depth", 0.45)};
panel_fake_lid_clearance = {params.get("panel_fake_lid_clearance", 0.10)};
// W1746A5: rzeczywisty zasięg detali panelu po stronie wnętrza, używany
// zarówno do przejęcia ich przez BODY, jak i do całkowitego wyczyszczenia LID.
front_panel_integrated_inside_depth = {params.get("front_panel_integrated_inside_depth", 2.3)};
back_panel_integrated_inside_depth = {params.get("back_panel_integrated_inside_depth", 2.3)};
panel_rail_w = {params["panel_rail_w"]};
panel_rail_d = {params["panel_rail_d"]};
panel_guide_top_clearance = {params["panel_guide_top_clearance"]};
panel_lid_rim_clear_h = (lid_style == "inner_rim") ? lid_rim_h + panel_guide_top_clearance : panel_guide_top_clearance;
panel_slide_lid_lock = {str(params["panel_slide_lid_lock"]).lower()};
panel_slide_lock_w = {params["panel_slide_lock_w"]};
panel_slide_lock_d = {params["panel_slide_lock_d"]};
panel_slide_lock_h = {params["panel_slide_lock_h"]};
front_panel_near_pcb = {str(params.get("front_panel_near_pcb", False)).lower()};
back_panel_near_pcb = {str(params.get("back_panel_near_pcb", False)).lower()};
front_panel_center_relief_w = {params.get("front_panel_center_relief_w", max(float(params.get("pcb_board_w", 50.0)) + 4.0, 20.0))};
back_panel_center_relief_w = {params.get("back_panel_center_relief_w", max(float(params.get("pcb_board_w", 50.0)) + 4.0, 20.0))};

lid_outer_w = case_w - 2 * lid_gap;
lid_outer_l = case_l - 2 * lid_gap;

rim_outer_w = inner_w - 2 * lid_gap;
rim_outer_l = inner_l - 2 * lid_gap;
rim_inner_w = rim_outer_w - 2 * lid_rim_wall;
rim_inner_l = rim_outer_l - 2 * lid_rim_wall;

outer_skirt_outer_w = case_w + 2 * lid_rim_wall;
outer_skirt_outer_l = case_l + 2 * lid_rim_wall;
outer_skirt_inner_w = case_w + 2 * lid_gap;
outer_skirt_inner_l = case_l + 2 * lid_gap;

// FIX271R: wspólna bezpieczna pozycja automatycznych słupków BODY,
// otworów montażowych LID i słupków LID. Uwzględnia największy promień
// elementu oraz luz pokrywki, dzięki czemu wszystkie osie pozostają zgodne.
auto_post_safe_r = max(max(post_d, lid_post_d), screw_head_d + clearance) / 2;
auto_post_edge = max(post_offset, auto_post_safe_r + lid_gap + 0.25);
auto_post_x = max(case_w / 2 - auto_post_edge, 0);
auto_post_y = max(case_l / 2 - auto_post_edge, 0);

// -------------------- TRYB EKSPORTU --------------------
export_mode = "{export_mode}";

// -------------------- BEZPIECZNE OGRANICZENIE PANELI --------------------
// FIX134: elementy pomocnicze paneli przycinamy do Z 0..case_h.
function z_clip_low(center_z, height_z) = max(center_z - height_z / 2, 0);
function z_clip_high(center_z, height_z) = min(center_z + height_z / 2, case_h);
function z_clip_h(center_z, height_z) = max(z_clip_high(center_z, height_z) - z_clip_low(center_z, height_z), 0.01);
function z_clip_center(center_z, height_z) = z_clip_low(center_z, height_z) + z_clip_h(center_z, height_z) / 2;

// FIX137:
// Panel front i panel back w trybie "wpuszczany od przodu" nie mogą wycinać dna.
// Dla zewnętrznych gniazd paneli dolną granicą jest grubość dna `bottom`,
// a nie samo Z=0.
function z_clip_low_panel_bottom(center_z, height_z) = max(center_z - height_z / 2, bottom);
function z_clip_high_panel_bottom(center_z, height_z) = min(center_z + height_z / 2, case_h);
function z_clip_h_panel_bottom(center_z, height_z) = max(z_clip_high_panel_bottom(center_z, height_z) - z_clip_low_panel_bottom(center_z, height_z), 0.01);
function z_clip_center_panel_bottom(center_z, height_z) = z_clip_low_panel_bottom(center_z, height_z) + z_clip_h_panel_bottom(center_z, height_z) / 2;


// ============================================================================
// MODUŁY PODSTAWOWE
// ============================================================================

// Zaokrąglony prostokąt 2D.
// Używany jako baza dla obudowy i pokrywy.
module rounded_rect_2d(w, l, r) {{
    rr = min(r, min(w, l) / 2 - 0.01);
    offset(r = rr)
        square([w - 2 * rr, l - 2 * rr], center = true);
}}

// Elipsa 2D / otwór owalny.
module ellipse_2d(w, h) {{
    scale([w / 2, h / 2])
        circle(r = 1);
}}

// Fasolka / slot 2D.
// Gdy w > h, fasolka jest pozioma.
// Gdy h > w, fasolka jest pionowa.
module slot_2d(w, h) {{
    rr = min(w, h) / 2;
    if (w >= h) {{
        hull() {{
            translate([-(w - h) / 2, 0]) circle(r = rr);
            translate([(w - h) / 2, 0]) circle(r = rr);
        }}
    }} else {{
        hull() {{
            translate([0, -(h - w) / 2]) circle(r = rr);
            translate([0, (h - w) / 2]) circle(r = rr);
        }}
    }}
}}

// Wspólny wybór kształtu otworu 2D.


module trapezoid_2d(top_w, bottom_w, h) {{
    polygon(points=[
        [-bottom_w/2, -h/2],
        [ bottom_w/2, -h/2],
        [ top_w/2,    h/2],
        [-top_w/2,    h/2]
    ]);
}}

module usb_b_2d(w, h) {{
    // USB-B: prawie kwadrat z ściętymi górnymi narożnikami.
    cut = min(w, h) * 0.22;
    polygon(points=[
        [-w/2, -h/2],
        [ w/2, -h/2],
        [ w/2,  h/2 - cut],
        [ w/2 - cut, h/2],
        [-w/2 + cut, h/2],
        [-w/2, h/2 - cut]
    ]);
}}

module micro_usb_2d(w, h) {{
    // Micro USB: lekki trapez, szerszy u góry.
    trapezoid_2d(w, w * 0.76, h);
}}

module mini_usb_2d(w, h) {{
    // Mini USB: trapez z mniej agresywnym zwężeniem.
    trapezoid_2d(w, w * 0.82, h);
}}

module hdmi_2d(w, h) {{
    // HDMI: trapez, szerszy u góry, węższy u dołu.
    trapezoid_2d(w, w * 0.72, h);
}}

module db9_2d(w, h, radius=0) {{
    // DB9 / D-sub: trapez z łagodnym zwężeniem na dole.
    // radius > 0 zaokrągla rogi trapezu metodą offset.
    rr = min(radius, min(w, h) / 2 - 0.01);
    if (rr > 0) {{
        offset(r = rr)
            offset(r = -rr)
                trapezoid_2d(w, w * 0.78, h);
    }} else {{
        trapezoid_2d(w, w * 0.78, h);
    }}
}}

module db9_module_2d(w, h, radius=0) {{
    // FIX252Y: otwór D-sub dla modułu DB9 PCB.
    // Rysunek złącza podaje 17.8 x 9.2 mm dla części D-sub; zachowujemy proporcję zwężenia starszego presetu.
    bottom_w = w * (17 / 19);
    rr = min(radius, min(w, h) / 2 - 0.01);
    if (rr > 0) {{
        offset(r = rr)
            offset(r = -rr)
                trapezoid_2d(w, bottom_w, h);
    }} else {{
        trapezoid_2d(w, bottom_w, h);
    }}
}}

module rj45_2d(w, h) {{
    // RJ45: główne okno + mały kanał na języczek/zatrzask.
    union() {{
        rounded_rect_2d(w, h * 0.86, min(1.2, min(w, h) / 8));
        translate([0, -h * 0.43])
            square([w * 0.42, h * 0.22], center=true);
    }}
}}

// FIX273P: wycinane wzory osłon wentylatora. Moduły zwracają WYŁĄCZNIE
// obszary do odjęcia od ściany, dlatego mostki i pierścienie pozostają materiałem.
module fan_grill_cross_2d(d) {{
    bar = max(d * 0.10, 1.2);
    hub = max(d * 0.20, 4.0);
    difference() {{
        circle(d=d);
        union() {{
            square([bar, d * 1.1], center=true);
            square([d * 1.1, bar], center=true);
            circle(d=hub);
        }}
    }}
}}

module fan_grill_rings_2d(d) {{
    bar = max(d * 0.055, 1.0);
    hub = max(d * 0.18, 3.8);
    difference() {{
        circle(d=d);
        union() {{
            circle(d=hub);
            square([bar, d * 1.1], center=true);
            square([d * 1.1, bar], center=true);
            difference() {{ circle(d=d*0.72); circle(d=max(d*0.72-2*bar,0.2)); }}
            difference() {{ circle(d=d*0.43); circle(d=max(d*0.43-2*bar,0.2)); }}
        }}
    }}
}}

module fan_grill_honeycomb_2d(d) {{
    cell = max(d / 6.2, 3.2);
    pitch_x = cell * 1.55;
    pitch_y = cell * 1.34;
    intersection() {{
        circle(d=d);
        union() {{
            for (row=[-4:4])
                for (col=[-4:4])
                    translate([col*pitch_x + ((row % 2)==0 ? 0 : pitch_x/2), row*pitch_y])
                        circle(d=cell, $fn=6);
        }}
    }}
}}

module fan_grill_slats_2d(d) {{
    slot_h = max(d * 0.095, 1.4);
    pitch = slot_h * 2.05;
    intersection() {{
        circle(d=d);
        union() {{
            for (yy=[-d/2:pitch:d/2])
                translate([0,yy]) rounded_rect_2d(d*1.05, slot_h, slot_h/2);
        }}
    }}
}}

module hole_shape_2d(shape, w, h, radius=0) {{
    rr = min(radius, min(w, h) / 2 - 0.01);

    if (shape == "circle") {{
        circle(d = w);
    }} else if (shape == "oval") {{
        ellipse_2d(w, h);
    }} else if (shape == "slot") {{
        slot_2d(w, h);
    }} else if (shape == "rounded") {{
        rounded_rect_2d(w, h, rr);
    }} else if (shape == "usb_b") {{
        usb_b_2d(w, h);
    }} else if (shape == "mini_usb") {{
        mini_usb_2d(w, h);
    }} else if (shape == "micro_usb") {{
        micro_usb_2d(w, h);
    }} else if (shape == "hdmi" || shape == "mini_hdmi" || shape == "micro_hdmi") {{
        hdmi_2d(w, h);
    }} else if (shape == "db9") {{
        db9_2d(w, h, rr);
    }} else if (shape == "db9_module") {{
        db9_module_2d(w, h, rr);
    }} else if (shape == "rj45") {{
        rj45_2d(w, h);
    }} else if (shape == "hexagon") {{
        polygon(points=[[0,h/2],[w/2,h/4],[w/2,-h/4],[0,-h/2],[-w/2,-h/4],[-w/2,h/4]]);
    }} else if (shape == "diamond") {{
        polygon(points=[[0,h/2],[w/2,0],[0,-h/2],[-w/2,0]]);
    }} else if (shape == "cross") {{
        union() {{ square([w,max(h*0.34,0.4)],center=true); square([max(w*0.34,0.4),h],center=true); }}
    }} else if (shape == "keyhole") {{
        union() {{ translate([0,h*0.22]) circle(d=min(w,h*0.58)); translate([0,-h*0.2]) square([max(w*0.38,0.5),h*0.55],center=true); }}
    }} else if (shape == "fan_grill_cross") {{
        fan_grill_cross_2d(min(w,h));
    }} else if (shape == "fan_grill_rings") {{
        fan_grill_rings_2d(min(w,h));
    }} else if (shape == "fan_grill_honeycomb") {{
        fan_grill_honeycomb_2d(min(w,h));
    }} else if (shape == "fan_grill_slats") {{
        fan_grill_slats_2d(min(w,h));
    }} else if (shape == "fan_post_ring" || shape == "fan_support_ring") {{
        difference() {{
            circle(d=min(w,h));
            circle(d=max(radius*2, 0.6));
        }}
    }} else if (shape == "fan_air_duct") {{
        // Podgląd przekroju kanału: większy z końców jako obrys zadaną ścianką.
        duct_d = max(w,h);
        difference() {{
            circle(d=duct_d);
            circle(d=max(duct_d - 2*max(radius,0.3), 0.6));
        }}
    }} else if (shape == "fan_filter_frame" || shape == "fan_filter_seat") {{
        // Kwadratowa ramka filtra / gniazdo siatki. radius oznacza szerokość pasa.
        band = max(radius, 0.5);
        difference() {{
            rounded_rect_2d(w, h, min(2.0, min(w,h)/5));
            rounded_rect_2d(max(w-2*band,0.8), max(h-2*band,0.8), min(1.4, max(min(w,h)/6,0.2)));
        }}
    }} else {{
        square([w, h], center = true);
    }}
}}

// Kształt 2D obudowy.
// corner_style:
// - "round"   = zaokrąglone narożniki
// - "chamfer" = skosy narożników
// - "sharp"   = ostre narożniki
module case_rect_2d(w, l, r) {{
    rr = min(r, min(w, l) / 2 - 0.01);

    if (corner_style == "round") {{
        rounded_rect_2d(w, l, rr);
    }} else if (corner_style == "chamfer") {{
        // Skos narożników. Działa podobnie do zaokrąglenia,
        // ale offset ma chamfer=true, więc zamiast łuku powstaje prosta faza.
        offset(delta = rr, chamfer = true)
            square([w - 2 * rr, l - 2 * rr], center = true);
    }} else {{
        square([w, l], center = true);
    }}
}}

// Bryła obudowy z wybranym typem narożników.
module case_box(w, l, h, r) {{
    linear_extrude(height = h)
        case_rect_2d(w, l, r);
}}

// Prostopadłościan z zaokrąglonymi narożnikami.
// Zostaje celowo, bo używają go zaokrąglone otwory i pokrywa.
module rounded_box(w, l, h, r) {{
    linear_extrude(height = h)
        rounded_rect_2d(w, l, r);
}}

// Wykonuje operację w czterech narożnikach.
module at_corners(offset_xy) {{
    for (sx = [-1, 1])
        for (sy = [-1, 1])
            translate([
                sx * (case_w / 2 - offset_xy),
                sy * (case_l / 2 - offset_xy),
                0
            ])
                children();
}}

// Słupek z otworem pod śrubę.
// Jeśli drukujesz pod wkręt do plastiku, otwór może być mniejszy.
// Jeśli pod śrubę M3 z gwintownikiem, zwykle 2.5-2.8 mm.
module screw_post_param(post_diam, post_height, post_hole_diam) {{
    difference() {{
        cylinder(d = post_diam, h = post_height);
        translate([0, 0, -0.1])
            cylinder(d = post_hole_diam, h = post_height + 0.2);
    }}
}}

module pcb_clip_screw_post_param(post_diam, post_height, post_hole_diam, back_dir=1) {{
    // FIX254F:
    // Słupek z otworem + JEDNA tylna podpórka zintegrowana od strony BACK.
    // Zgodnie z uwagą użytkownika:
    // - okrągła część jest przesunięta w kierunku BACK,
    // - podpórka jest NAD słupkiem, za otworem,
    // - całość jest jednym elementem,
    // - bez generowania osobnych zatrzasków.
    support_w = max(pcb_clip_lip_w, post_diam * 0.9);
    support_d = max(pcb_clip_lip_len, 1.2);
    support_blade_th = max(pcb_clip_lip_th, 1.2);
    slot_h = max(body_post_slot_h, 0.4);
    top_lip = max(body_post_slot_wall, 0.4);
    support_extra_h = slot_h + top_lip;
    // Przesunięcie walca do tyłu: jego tylna część dochodzi do końca podpórki.
    post_shift_y = back_dir * (support_d / 2);
    // Pionowa podpórka startuje od górnej powierzchni słupka i idzie w górę.
    support_center_y = post_shift_y + back_dir * max(post_diam / 2 - support_blade_th / 2, 0);

    union() {{
        // Podstawowy słupek z otworem pod śrubę, przesunięty w kierunku BACK.
        translate([0, post_shift_y, 0])
            screw_post_param(post_diam, post_height, post_hole_diam);

        // Jedna tylna podpórka nad słupkiem, złączona z walcem.
        // To na niej/od niej opiera się tył płytki.
        translate([0, support_center_y, post_height + support_extra_h / 2])
            cube([support_w, support_blade_th, support_extra_h], center=true);
    }}
}}
module pcb_slot_post_param(post_diam, post_height) {{
    // FIX143:
    // Walcowy słupek z bocznym nacięciem pod PCB.
    // Bez prostokątnej nadbudowy: cały element zostaje walcem, a szczelina jest
    // wycięta w jego boku na wysokości płytki.
    //
    // post_height = wysokość podparcia / dolna krawędź szczeliny PCB.
    // body_post_slot_h = grubość/luz szczeliny PCB.
    // body_post_slot_depth = głębokość nacięcia w walec, zwykle ok. połowy średnicy.
    // body_post_slot_wall = materiał nad płytką, czyli górna warga walca.
    slot_h = max(body_post_slot_h, 0.4);
    slot_depth = min(max(body_post_slot_depth, 0.2), post_diam);
    top_lip = max(body_post_slot_wall, 0.4);
    total_h = post_height + slot_h + top_lip;

    difference() {{
        cylinder(d = post_diam, h = total_h);

        // Boczne nacięcie wchodzące od strony Y- do środka słupka.
        // Szerokość X jest większa od średnicy, żeby cięcie objęło cały bok walca.
        translate([0, -post_diam / 2 + slot_depth / 2, post_height + slot_h / 2])
            cube([post_diam + 0.6, slot_depth + 0.2, slot_h], center=true);
    }}
}}

module screw_post() {{
    screw_post_param(post_d, post_h, screw_hole_d);
}}


// ============================================================================
// OTWORY TECHNICZNE
// ============================================================================

// Prostokątny otwór w ścianie przedniej lub tylnej.
// x_pos = pozycja w osi X
// z_pos = wysokość środka otworu od dna
// w     = szerokość otworu
// h     = wysokość otworu
//
// POPRAWKA v0.2 FIX3:
// Otwór musi przechodzić od zewnętrznej powierzchni ściany do wnętrza obudowy.
// W poprzedniej wersji sześcian tnący był za bardzo przesunięty na zewnątrz,
// więc przy grubszej ściance robił tylko wgłębienie.
module rectangular_hole_front_back(x_pos, z_pos, w, h, is_back=false) {{
    cut_extra = 1.2;  // zapas cięcia, żeby OpenSCAD na pewno przebił ściankę

    active_wall = is_back ? wall_back : wall_front;

    // Przód: ściana od -case_l/2 do -case_l/2 + wall_front
    // Tył:   ściana od  case_l/2 - wall_back do  case_l/2
    y_center = is_back
        ? case_l / 2 - wall_back / 2
        : -case_l / 2 + wall_front / 2;

    translate([x_pos, y_center, z_pos])
        cube([w, active_wall + cut_extra, h], center = true);
}}

// Prostokątny otwór w lewej lub prawej ścianie.
// y_pos = pozycja w osi Y
// z_pos = wysokość środka otworu od dna
// w     = szerokość otworu w osi Y
// h     = wysokość otworu w osi Z
//
// POPRAWKA v0.2 FIX3:
// Analogicznie jak wyżej — cięcie idzie przez całą grubość ścianki.
module rectangular_hole_left_right(y_pos, z_pos, w, h, is_right=false) {{
    cut_extra = 1.2;

    active_wall = is_right ? wall_right : wall_left;

    // Lewa:  ściana od -case_w/2 do -case_w/2 + wall_left
    // Prawa: ściana od  case_w/2 - wall_right do  case_w/2
    x_center = is_right
        ? case_w / 2 - wall_right / 2
        : -case_w / 2 + wall_left / 2;

    translate([x_center, y_pos, z_pos])
        cube([active_wall + cut_extra, w, h], center = true);
}}

// Prostokątny otwór w pokrywie.
// x_pos/y_pos = pozycja środka otworu
// w/l         = wymiary otworu
module rectangular_hole_lid(x_pos, y_pos, w, l) {{
    translate([x_pos, y_pos, -0.1])
        cube([w, l, lid_th + 0.3], center = false);
}}

// Zaokrąglony prostokątny otwór w ścianie przedniej lub tylnej.
// To jest lepsze dla USB-C, microUSB, małych przełączników itp.
// radius = promień narożnika otworu.
module rounded_hole_front_back(x_pos, z_pos, w, h, radius, is_back=false) {{
    cut_extra = 1.2;

    active_wall = is_back ? wall_back : wall_front;

    y_center = is_back
        ? case_l / 2 - wall_back / 2
        : -case_l / 2 + wall_front / 2;

    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height = active_wall + cut_extra, center = true)
                rounded_rect_2d(w, h, radius);
}}

// Zaokrąglony prostokątny otwór w lewej lub prawej ścianie.
// radius = promień narożnika otworu.
module rounded_hole_left_right(y_pos, z_pos, w, h, radius, is_right=false) {{
    cut_extra = 1.2;

    active_wall = is_right ? wall_right : wall_left;

    x_center = is_right
        ? case_w / 2 - wall_right / 2
        : -case_w / 2 + wall_left / 2;

    translate([x_center, y_pos, z_pos])
        rotate([90, 0, 90])
            linear_extrude(height = active_wall + cut_extra, center = true)
                rounded_rect_2d(w, h, radius);
}}

// Zaokrąglony prostokątny otwór w pokrywie.
// Dla pokrywy w i l są wymiarami w płaszczyźnie X/Y.
module rounded_hole_lid(x_pos, y_pos, w, l, radius) {{
    translate([x_pos, y_pos, -0.1])
        linear_extrude(height = lid_th + 0.3)
            rounded_rect_2d(w, l, radius);
}}

// W1745C3B: przelot przez cylindryczny fragment pionowego narożnika BODY.
// a0/a1 są kątami globalnymi XY w stopniach, zgodnymi z ćwiartkami case_box().
//
// WAŻNE: corner_r jest promieniem ZEWNĘTRZNEJ powierzchni obudowy, a wnętrze
// narożnika ma promień corner_r-max_wall. Poprzednia wersja dodawała 1.2 mm
// po obu stronach pierścienia, czyli wycinała o 2.4 mm więcej radialnie.
// Tutaj zostaje tylko mały techniczny overlap 0.30 mm potrzebny do pewnego CSG.
module corner_wrap_arc_cut(cx, cy, z_pos, h, a0, a1) {{
    radial_overlap = 0.30;
    r_out = max(corner_r + radial_overlap, 0.1);
    r_in = max(corner_r - max_wall - radial_overlap, 0.01);
    da = max(a1 - a0, 0);
    if (da > 0.001)
        translate([cx, cy, 0])
            rotate([0, 0, a0])
                rotate_extrude(angle=da, convexity=10, $fn=max(12, ceil(da * 1.5)))
                    translate([r_in, z_pos - h/2 - 0.02])
                        square([max(r_out-r_in, 0.1), h + 0.04], center=false);
}}

// W1745C3B: fragment szczeliny po jednej z płaskich ścian.
// outer_sign wskazuje PRAWDZIWY zewnętrzny koniec całej szczeliny (+1/-1).
// Drugi koniec jest stykiem z łukiem i musi być PROSTY — nie wolno tworzyć tam
// drugiego zaokrąglonego „kapsla”, bo powstaje przerwa ściana↔łuk.
module corner_wrap_fragment_2d(shape, w, h, radius=0, outer_sign=1) {{
    ww = max(w, 0.01);
    hh = max(h, 0.01);
    base_r = (shape == "slot") ? min(ww, hh) / 2 :
             (shape == "oval") ? min(ww, hh) / 2 : radius;
    rr = min(max(base_r, 0), min(ww, hh) / 2 - 0.001);

    if (shape == "rect" || rr <= 0.001) {{
        square([ww, hh], center=true);
    }} else if (shape == "oval") {{
        // Zachowaj eliptyczny PRAWDZIWY koniec. Połowę od strony seam
        // wypełniamy do pełnej wysokości, aby nie powstał drugi owalny kapsel.
        union() {{
            ellipse_2d(ww, hh);
            if (outer_sign >= 0)
                translate([-ww/4, 0]) square([ww/2 + 0.002, hh], center=true);
            else
                translate([ ww/4, 0]) square([ww/2 + 0.002, hh], center=true);
        }}
    }} else {{
        // rounded/slot: normalny profil na prawdziwym końcu, prosty seam.
        union() {{
            rounded_rect_2d(ww, hh, rr);
            if (outer_sign >= 0)
                translate([-ww/2 + rr/2, 0]) square([rr + 0.002, hh], center=true);
            else
                translate([ ww/2 - rr/2, 0]) square([rr + 0.002, hh], center=true);
        }}
    }}
}}

module corner_wrap_fragment_front_back(x_pos, z_pos, w, h, shape="rect", radius=0, is_back=false, outer_sign=1) {{
    cut_extra = 1.2;
    active_wall = is_back ? wall_back : wall_front;
    y_center = is_back ? case_l / 2 - wall_back / 2 : -case_l / 2 + wall_front / 2;
    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height = active_wall + cut_extra, center = true)
                corner_wrap_fragment_2d(shape, w, h, radius, outer_sign);
}}

module corner_wrap_fragment_left_right(y_pos, z_pos, w, h, shape="rect", radius=0, is_right=false, outer_sign=1) {{
    cut_extra = 1.2;
    active_wall = is_right ? wall_right : wall_left;
    x_center = is_right ? case_w / 2 - wall_right / 2 : -case_w / 2 + wall_left / 2;
    translate([x_center, y_pos, z_pos])
        rotate([90, 0, 90])
            linear_extrude(height = active_wall + cut_extra, center = true)
                corner_wrap_fragment_2d(shape, w, h, radius, outer_sign);
}}

// W1745K: wspólna orientacja profilu 2D dla otworów, wgłębień i ozdobników.
// Kąt jest liczony w płaszczyźnie aktualnej ściany. Domyślne 0° zachowuje
// pełną zgodność ze starszymi projektami i wszystkimi istniejącymi wywołaniami.
module oriented_hole_shape_2d(shape, w, h, radius=0, angle=0) {{
    rotate([0, 0, angle])
        hole_shape_2d(shape, w, h, radius);
}}

module shaped_hole_front_back(x_pos, z_pos, w, h, shape="rect", radius=0, is_back=false, angle=0) {{
    cut_extra = 1.2;
    active_wall = is_back ? wall_back : wall_front;

    y_center = is_back
        ? case_l / 2 - wall_back / 2
        : -case_l / 2 + wall_front / 2;

    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height = active_wall + cut_extra, center = true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

// W1746A6: finalny „tunel” otworu panelu scalonego. Standardowy
// shaped_hole_front_back() przecina ścianę, ale później body() dodaje kolejne
// dodatnie bryły. Ten cutter czyści światło otworu po złożeniu całego BODY.
module integrated_panel_final_hole_front_back(x_pos, z_pos, w, h, shape="rect", radius=0, is_back=false, angle=0) {{
    active_wall = is_back ? wall_back : wall_front;
    inside_need = max(
        is_back ? back_panel_integrated_inside_depth : front_panel_integrated_inside_depth,
        shell_joint_th + shell_joint_clearance + 0.8,
        1.2
    );
    outside_extra = 0.8;
    inside_extra = inside_need + 0.8;
    cut_depth = active_wall + outside_extra + inside_extra;
    y_center = is_back
        ? case_l / 2 - (active_wall + inside_extra - outside_extra) / 2
        : -case_l / 2 + (active_wall + inside_extra - outside_extra) / 2;

    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height = cut_depth, center = true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module integrated_panel_final_through_cuts() {{
    {params["integrated_panel_final_cuts_scad"]}
}}

module shaped_hole_left_right(y_pos, z_pos, w, h, shape="rect", radius=0, is_right=false, angle=0) {{
    cut_extra = 1.2;
    active_wall = is_right ? wall_right : wall_left;

    x_center = is_right
        ? case_w / 2 - wall_right / 2
        : -case_w / 2 + wall_left / 2;

    translate([x_center, y_pos, z_pos])
        rotate([90, 0, 90])
            linear_extrude(height = active_wall + cut_extra, center = true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_hole_lid(x_pos, y_pos, w, h, shape="rect", radius=0, angle=0) {{
    // W1740B: przelot musi przejść przez klasyczny LID oraz dach górnej
    // połówki. Dodatni zapas po obu stronach usuwa styki współpłaszczyznowe,
    // które w F5 wyglądały jak zarys, a w STL mogły nie utworzyć otworu.
    through_th = max(lid_th, shell_upper_top_th);
    cut_overlap = 0.6;
    translate([x_pos, y_pos, -cut_overlap])
        linear_extrude(height = through_th + 2 * cut_overlap)
            oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_hole_bottom(x_pos, y_pos, w, h, shape="rect", radius=0, angle=0) {{
    translate([x_pos, y_pos, -0.1])
        linear_extrude(height = bottom + 0.3)
            oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_hole_bottom_final_stack(x_pos, y_pos, w, h, shape="rect", radius=0, angle=0) {{
    // FIX271ZY: przelot przez gotowe BODY, takze przez pozniej dodane elementy LiPo.
    translate([x_pos, y_pos, -0.2])
        linear_extrude(height = case_h + 0.4)
            oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_recess_front_back(x_pos, z_pos, w, h, shape="rect", radius=0, depth=1, is_back=false, angle=0) {{
    // Wgłębienie/kieszeń bez przebicia ściany.
    active_wall = is_back ? wall_back : wall_front;
    d = min(max(depth, 0.01), max(active_wall - 0.05, 0.01));
    y_center = is_back
        ? case_l / 2 - d / 2 + 0.01
        : -case_l / 2 + d / 2 - 0.01;

    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height = d + 0.04, center = true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_recess_left_right(y_pos, z_pos, w, h, shape="rect", radius=0, depth=1, is_right=false, angle=0) {{
    active_wall = is_right ? wall_right : wall_left;
    d = min(max(depth, 0.01), max(active_wall - 0.05, 0.01));
    x_center = is_right
        ? case_w / 2 - d / 2 + 0.01
        : -case_w / 2 + d / 2 - 0.01;

    translate([x_center, y_pos, z_pos])
        rotate([90, 0, 90])
            linear_extrude(height = d + 0.04, center = true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_recess_lid(x_pos, y_pos, w, h, shape="rect", radius=0, depth=1, angle=0) {{
    d = min(max(depth, 0.01), max(lid_th - 0.05, 0.01));
    translate([x_pos, y_pos, lid_th - d - 0.01])
        linear_extrude(height = d + 0.04)
            oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_recess_lid_inside(x_pos, y_pos, w, h, shape="rect", radius=0, depth=1, angle=0) {{
    // FIX239M: wgłębienie od środka pokrywki zaczyna się od spodniej strony LID
    // i nie może przechodzić na wylot, jeśli feature_mode = recess.
    d = min(max(depth, 0.01), max(lid_th - 0.05, 0.01));
    translate([x_pos, y_pos, -0.01])
        linear_extrude(height = d + 0.04)
            oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_recess_bottom(x_pos, y_pos, w, h, shape="rect", radius=0, depth=1, angle=0) {{
    d = min(max(depth, 0.01), max(bottom - 0.05, 0.01));
    translate([x_pos, y_pos, -0.01])
        linear_extrude(height = d + 0.04)
            oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module fan_air_duct_3d(start_d, end_d, wall_th, duct_h, center_mode=true) {{
    sd = max(start_d, 1.0);
    ed = max(end_d, 1.0);
    wt = min(max(wall_th, 0.3), sd/2-0.1);
    scale_v = max(ed / sd, 0.05);
    linear_extrude(height=max(duct_h,0.01), center=center_mode, scale=scale_v)
        difference() {{
            circle(d=sd);
            circle(d=max(sd - 2*wt, 0.6));
        }}
}}

module shaped_raised_front_back(x_pos, z_pos, w, h, shape="rect", radius=0, height=1, is_back=false, angle=0) {{
    // Wypukły element / nadlew na zewnątrz ściany.
    d = max(height, 0.01);
    y_center = is_back
        ? case_l / 2 + d / 2
        : -case_l / 2 - d / 2;

    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height = d, center = true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_raised_left_right(y_pos, z_pos, w, h, shape="rect", radius=0, height=1, is_right=false, angle=0) {{
    d = max(height, 0.01);
    x_center = is_right
        ? case_w / 2 + d / 2
        : -case_w / 2 - d / 2;

    translate([x_center, y_pos, z_pos])
        rotate([90, 0, 90])
            linear_extrude(height = d, center = true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_recess_front_back_inside(x_pos, z_pos, w, h, shape="rect", radius=0, depth=1, is_back=false, angle=0) {{
    // FIX273S: wgłębienie od wewnętrznej strony ściany FRONT/BACK.
    active_wall = is_back ? wall_back : wall_front;
    d = min(max(depth, 0.01), max(active_wall - 0.05, 0.01));
    y_inner = is_back ? case_l / 2 - active_wall : -case_l / 2 + active_wall;
    y_center = is_back ? y_inner + d / 2 - 0.01 : y_inner - d / 2 + 0.01;
    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height = d + 0.04, center = true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_recess_front_back_inside_preserve_outer_skin(x_pos, z_pos, w, h, shape="rect", radius=0, depth=1, is_back=false, angle=0) {{
    // W1746B3F: dokładne wybranie od INSIDE dla stopniowanego gniazda switcha.
    // Naddatek CSG wychodzi wyłącznie do wnętrza obudowy. Nie wolno go dodawać
    // w stronę zewnętrznego lica, bo przy kołnierzu 0.1 mm potrafił skasować
    // całą cienką ściankę i w podglądzie OpenSCAD powstawała duża dziura.
    active_wall = is_back ? wall_back : wall_front;
    d = min(max(depth, 0.001), max(active_wall - 0.001, 0.001));
    guard = min(0.02, max(d / 4, 0.002));
    y_inner = is_back ? case_l / 2 - active_wall : -case_l / 2 + active_wall;
    y_center = is_back
        ? y_inner + (d - guard) / 2
        : y_inner - (d - guard) / 2;
    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height = d + guard, center = true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_recess_left_right_inside(y_pos, z_pos, w, h, shape="rect", radius=0, depth=1, is_right=false, angle=0) {{
    // FIX273S: wgłębienie od wewnętrznej strony ściany LEFT/RIGHT.
    active_wall = is_right ? wall_right : wall_left;
    d = min(max(depth, 0.01), max(active_wall - 0.05, 0.01));
    x_inner = is_right ? case_w / 2 - active_wall : -case_w / 2 + active_wall;
    x_center = is_right ? x_inner - d / 2 + 0.01 : x_inner + d / 2 - 0.01;
    translate([x_center, y_pos, z_pos])
        rotate([90, 0, 90])
            linear_extrude(height = d + 0.04, center = true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_raised_front_back_inside(x_pos, z_pos, w, h, shape="rect", radius=0, height=1, is_back=false, angle=0) {{
    // FIX273S: wypukły element od środka FRONT/BACK, np. słupek wentylatora.
    d = max(height, 0.01);
    active_wall = is_back ? wall_back : wall_front;
    y_inner = is_back ? case_l / 2 - active_wall : -case_l / 2 + active_wall;
    y_center = is_back ? y_inner - d / 2 : y_inner + d / 2;
    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            if (shape == "fan_air_duct")
                fan_air_duct_3d(w, h, radius, d, true);
            else
                linear_extrude(height = d, center = true)
                    oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_raised_left_right_inside(y_pos, z_pos, w, h, shape="rect", radius=0, height=1, is_right=false, angle=0) {{
    // FIX273S: wypukły element od środka LEFT/RIGHT, np. słupek wentylatora.
    d = max(height, 0.01);
    active_wall = is_right ? wall_right : wall_left;
    x_inner = is_right ? case_w / 2 - active_wall : -case_w / 2 + active_wall;
    x_center = is_right ? x_inner - d / 2 : x_inner + d / 2;
    translate([x_center, y_pos, z_pos])
        rotate([90, 0, 90])
            if (shape == "fan_air_duct")
                fan_air_duct_3d(w, h, radius, d, true);
            else
                linear_extrude(height = d, center = true)
                    oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_raised_lid(x_pos, y_pos, w, h, shape="rect", radius=0, height=1, angle=0) {{
    translate([x_pos, y_pos, lid_th])
        linear_extrude(height = max(height, 0.01))
            oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_raised_bottom(x_pos, y_pos, w, h, shape="rect", radius=0, height=1, angle=0) {{
    d = max(height, 0.01);
    translate([x_pos, y_pos, -d])
        linear_extrude(height = d)
            oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_recess_bottom_inside(x_pos, y_pos, w, h, shape="rect", radius=0, depth=1, angle=0) {{
    // Wgłębienie od środka dna BODY, bez przebijania na zewnątrz.
    d = min(max(depth, 0.01), max(bottom - 0.05, 0.01));
    translate([x_pos, y_pos, bottom - d - 0.01])
        linear_extrude(height = d + 0.04)
            oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_raised_bottom_inside(x_pos, y_pos, w, h, shape="rect", radius=0, height=1, angle=0) {{
    // Wypukły element od środka dna BODY.
    d = max(height, 0.01);
    translate([x_pos, y_pos, bottom])
        if (shape == "fan_air_duct")
            fan_air_duct_3d(w, h, radius, d, false);
        else
            linear_extrude(height = d)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module shaped_raised_lid_inside(x_pos, y_pos, w, h, shape="rect", radius=0, height=1, angle=0) {{
    // FIX239M: wypukłość od środka pokrywki idzie na spodniej stronie LID.
    d = max(height, 0.01);
    translate([x_pos, y_pos, -d])
        if (shape == "fan_air_duct")
            fan_air_duct_3d(w, h, radius, d, false);
        else
            linear_extrude(height = d)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module text_shape_2d(txt, size=6, font_name="Liberation Sans", align="center", stroke_boost=-1) {{
    halign_value = align == "left" ? "left" : (align == "right" ? "right" : "center");
    // FIX274G: tekst z OpenSCAD bywa zbyt cienki dla dyszy 0.4 mm.
    // Delikatny offset 2D daje literom realną szerokość, więc slicer nie
    // zostawia samych obrysów ani urwanych fragmentów napisu.
    boost = stroke_boost < 0 ? min(max(size * 0.035, 0.12), 0.22) : max(stroke_boost, 0);
    offset(delta=boost)
        text(txt, size=size, font=font_name, halign=halign_value, valign="center");
}}

module text_cut_front_back(txt, x_pos, z_pos, size=6, depth=1, rot=0, font_name="Liberation Sans", align="center", is_back=false, cut_through=true) {{
    active_wall = is_back ? wall_back : wall_front;
    d = cut_through ? active_wall + 1.2 : min(max(depth, 0.01), max(active_wall - 0.05, 0.01));
    y_center = is_back ? case_l / 2 - d / 2 + 0.01 : -case_l / 2 + d / 2 - 0.01;
    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height=d + 0.04, center=true)
                if (is_back)
                    mirror([1, 0, 0])
                        rotate([0, 0, rot])
                            text_shape_2d(txt, size, font_name, align);
                else
                    rotate([0, 0, rot])
                        text_shape_2d(txt, size, font_name, align);
}}

module text_raised_front_back(txt, x_pos, z_pos, size=6, height=1, rot=0, font_name="Liberation Sans", align="center", is_back=false) {{
    d = max(height, 0.45);
    y_center = is_back ? case_l / 2 + d / 2 : -case_l / 2 - d / 2;
    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height=d, center=true)
                if (is_back)
                    mirror([1, 0, 0])
                        rotate([0, 0, rot])
                            text_shape_2d(txt, size, font_name, align);
                else
                    rotate([0, 0, rot])
                        text_shape_2d(txt, size, font_name, align);
}}

module text_cut_left_right(txt, y_pos, z_pos, size=6, depth=1, rot=0, font_name="Liberation Sans", align="center", is_right=false, cut_through=true) {{
    active_wall = is_right ? wall_right : wall_left;
    d = cut_through ? active_wall + 1.2 : min(max(depth, 0.01), max(active_wall - 0.05, 0.01));
    x_center = is_right ? case_w / 2 - d / 2 + 0.01 : -case_w / 2 + d / 2 - 0.01;
    translate([x_center, y_pos, z_pos])
        rotate([90, 0, 90])
            linear_extrude(height=d + 0.04, center=true)
                if (!is_right)
                    mirror([1, 0, 0])
                        rotate([0, 0, rot])
                            text_shape_2d(txt, size, font_name, align);
                else
                    rotate([0, 0, rot])
                        text_shape_2d(txt, size, font_name, align);
}}

module text_raised_left_right(txt, y_pos, z_pos, size=6, height=1, rot=0, font_name="Liberation Sans", align="center", is_right=false) {{
    d = max(height, 0.45);
    x_center = is_right ? case_w / 2 + d / 2 : -case_w / 2 - d / 2;
    translate([x_center, y_pos, z_pos])
        rotate([90, 0, 90])
            linear_extrude(height=d, center=true)
                if (!is_right)
                    mirror([1, 0, 0])
                        rotate([0, 0, rot])
                            text_shape_2d(txt, size, font_name, align);
                else
                    rotate([0, 0, rot])
                        text_shape_2d(txt, size, font_name, align);
}}


// FIX271ZA: napisy na wewnętrznych powierzchniach ścian BODY.
module text_cut_front_back_inside(txt, x_pos, z_pos, size=6, depth=1, rot=0, font_name="Liberation Sans", align="center", is_back=false, cut_through=false) {{
    active_wall = is_back ? wall_back : wall_front;
    d = cut_through ? active_wall + 0.4 : min(max(depth, 0.01), max(active_wall - 0.05, 0.01));
    inner_face = is_back ? case_l / 2 - wall_back : -case_l / 2 + wall_front;
    y_center = is_back ? inner_face + d / 2 - 0.01 : inner_face - d / 2 + 0.01;
    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height=d + 0.04, center=true)
                if (is_back)
                    rotate([0, 0, rot]) text_shape_2d(txt, size, font_name, align);
                else
                    mirror([1, 0, 0]) rotate([0, 0, rot]) text_shape_2d(txt, size, font_name, align);
}}

module text_raised_front_back_inside(txt, x_pos, z_pos, size=6, height=1, rot=0, font_name="Liberation Sans", align="center", is_back=false) {{
    // FIX271ZB: napis musi minimalnie wejść w ścianę. Sam styk powierzchni
    // (bez objętości wspólnej) bywa pomijany przez CSG/CGAL.
    d = max(height, 0.45);
    overlap = min(0.10, is_back ? wall_back / 3 : wall_front / 3);
    inner_face = is_back ? case_l / 2 - wall_back : -case_l / 2 + wall_front;
    y_center = is_back ? inner_face + (overlap - d) / 2 : inner_face + (d - overlap) / 2;
    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height=d + overlap, center=true)
                if (is_back)
                    rotate([0, 0, rot]) text_shape_2d(txt, size, font_name, align);
                else
                    mirror([1, 0, 0]) rotate([0, 0, rot]) text_shape_2d(txt, size, font_name, align);
}}

module text_cut_left_right_inside(txt, y_pos, z_pos, size=6, depth=1, rot=0, font_name="Liberation Sans", align="center", is_right=false, cut_through=false) {{
    active_wall = is_right ? wall_right : wall_left;
    d = cut_through ? active_wall + 0.4 : min(max(depth, 0.01), max(active_wall - 0.05, 0.01));
    inner_face = is_right ? case_w / 2 - wall_right : -case_w / 2 + wall_left;
    x_center = is_right ? inner_face + d / 2 - 0.01 : inner_face - d / 2 + 0.01;
    translate([x_center, y_pos, z_pos])
        rotate([90, 0, 90])
            linear_extrude(height=d + 0.04, center=true)
                if (is_right)
                    mirror([1, 0, 0]) rotate([0, 0, rot]) text_shape_2d(txt, size, font_name, align);
                else
                    rotate([0, 0, rot]) text_shape_2d(txt, size, font_name, align);
}}

module text_raised_left_right_inside(txt, y_pos, z_pos, size=6, height=1, rot=0, font_name="Liberation Sans", align="center", is_right=false) {{
    // FIX271ZB: techniczne wtopienie napisu w wewnętrzną powierzchnię ściany.
    d = max(height, 0.45);
    overlap = min(0.10, is_right ? wall_right / 3 : wall_left / 3);
    inner_face = is_right ? case_w / 2 - wall_right : -case_w / 2 + wall_left;
    x_center = is_right ? inner_face + (overlap - d) / 2 : inner_face + (d - overlap) / 2;
    translate([x_center, y_pos, z_pos])
        rotate([90, 0, 90])
            linear_extrude(height=d + overlap, center=true)
                if (is_right)
                    mirror([1, 0, 0]) rotate([0, 0, rot]) text_shape_2d(txt, size, font_name, align);
                else
                    rotate([0, 0, rot]) text_shape_2d(txt, size, font_name, align);
}}

module text_cut_bottom_inside(txt, x_pos, y_pos, size=6, depth=1, rot=0, font_name="Liberation Sans", align="center", cut_through=false) {{
    d = cut_through ? bottom + 0.4 : min(max(depth, 0.01), max(bottom - 0.05, 0.01));
    translate([x_pos, y_pos, bottom - d - 0.01])
        linear_extrude(height=d + 0.04)
            rotate([0, 0, rot]) text_shape_2d(txt, size, font_name, align);
}}

module text_raised_bottom_inside(txt, x_pos, y_pos, size=6, height=1, rot=0, font_name="Liberation Sans", align="center") {{
    // FIX271ZB: 0.10 mm wtopienia w dno gwarantuje poprawną sumę brył.
    d = max(height, 0.45);
    overlap = min(0.10, bottom / 3);
    translate([x_pos, y_pos, bottom - overlap])
        linear_extrude(height=d + overlap)
            rotate([0, 0, rot]) text_shape_2d(txt, size, font_name, align);
}}

module text_cut_lid(txt, x_pos, y_pos, size=6, depth=1, rot=0, font_name="Liberation Sans", align="center", cut_through=true) {{
    d = cut_through ? lid_th + 0.4 : min(max(depth, 0.01), max(lid_th - 0.05, 0.01));
    z0 = cut_through ? -0.1 : lid_th - d - 0.01;
    translate([x_pos, y_pos, z0])
        linear_extrude(height=d + 0.04)
            rotate([0, 0, rot])
                text_shape_2d(txt, size, font_name, align);
}}

module text_raised_lid(txt, x_pos, y_pos, size=6, height=1, rot=0, font_name="Liberation Sans", align="center") {{
    // FIX278W631: wypukły napis musi wejść minimalnie w dach LID.
    // Start dokładnie na powierzchni tworzył osobną skorupę STL dla każdej litery.
    d = max(height, 0.45);
    overlap = min(0.30, max(lid_th, 0.90) / 3);
    translate([x_pos, y_pos, lid_th - overlap])
        linear_extrude(height=d + overlap)
            rotate([0, 0, rot])
                text_shape_2d(txt, size, font_name, align);
}}

module text_cut_bottom(txt, x_pos, y_pos, size=6, depth=1, rot=0, font_name="Liberation Sans", align="center", cut_through=true) {{
    // Bottom is viewed/printed from -Z, so mirror 2D text once to avoid a reversed inscription.
    d = cut_through ? bottom + 0.4 : min(max(depth, 0.01), max(bottom - 0.05, 0.01));
    translate([x_pos, y_pos, -0.1])
        linear_extrude(height=d + 0.04)
            mirror([1, 0, 0])
                rotate([0, 0, rot])
                    text_shape_2d(txt, size, font_name, align);
}}

module text_raised_bottom(txt, x_pos, y_pos, size=6, height=1, rot=0, font_name="Liberation Sans", align="center") {{
    // FIX278W1715N: napis na zewnętrznym BOTTOM musi wejść minimalnie w dno.
    // Start dokładnie na Z=0 tworzył tylko współpłaszczyznowy styk liter z BODY,
    // przez co Manifold/OpenSCAD potrafił długo liczyć i nie zwracał overlayu.
    // Bottom jest oglądany od -Z, dlatego tekst pozostaje lustrzany w 2D.
    d = max(height, 0.45);
    overlap = min(0.10, bottom / 3);
    translate([x_pos, y_pos, -d])
        linear_extrude(height=d + overlap)
            mirror([1, 0, 0])
                rotate([0, 0, rot])
                    text_shape_2d(txt, size, font_name, align);
}}

module text_cut_lid_inside(txt, x_pos, y_pos, size=6, depth=1, rot=0, font_name="Liberation Sans", align="center", cut_through=true) {{
    // LID inside is viewed/printed from -Z, so mirror 2D text once to avoid a reversed inscription.
    d = cut_through ? lid_th + 0.4 : min(max(depth, 0.01), max(lid_th - 0.05, 0.01));
    z0 = cut_through ? -0.1 : -0.01;
    translate([x_pos, y_pos, z0])
        linear_extrude(height=d + 0.04)
            mirror([1, 0, 0])
                rotate([0, 0, rot])
                    text_shape_2d(txt, size, font_name, align);
}}

module text_raised_lid_inside(txt, x_pos, y_pos, size=6, height=1, rot=0, font_name="Liberation Sans", align="center") {{
    // FIX278W631: napisy widoczne w raporcie W629/W630 były napisami od
    // wewnętrznej strony LID, a nie napisami zewnętrznymi. W trybie dwóch
    // połówek 0.10 mm nie dawało pewnej objętości wspólnej po renderze CGAL.
    // 0.30 mm pozostaje technicznym, niewidocznym wtopieniem w dach.
    d = max(height, 0.45);
    overlap = min(0.30, max(lid_th, 0.90) / 3);
    translate([x_pos, y_pos, -d])
        render(convexity=10)
            linear_extrude(height=d + overlap)
                mirror([1, 0, 0])
                    rotate([0, 0, rot])
                        text_shape_2d(txt, size, font_name, align);
}}


"""

def _render_rectangular_body_scad(params):
    """Renderuje blok SCAD dolnej części BODY."""
    return f"""// ============================================================================
// DOLNA CZĘŚĆ OBUDOWY
// ============================================================================

module body_shell_without_holes() {{
    difference() {{
        // Zewnętrzna bryła.
        case_box(case_w, case_l, case_h, corner_r);

        // Wydrążenie wnętrza od góry.
        // Przy różnych grubościach ścian wnętrze nie jest idealnie w środku,
        // tylko przesuwa się tak, aby każda ściana miała ustawioną grubość.
        translate([inner_x, inner_y, bottom])
            case_box(
                inner_w,
                inner_l,
                case_h + 0.2,
                max(corner_r - max_wall, 0.1)
            );
    }}
}}

module body_snap_receiver_cuts() {{
    // Gniazda odpowiadające zatrzaskom bocznym pokrywki.
    // Pozycje i wymiary bazują na tych samych parametrach co wypustki pokrywki.
    if (body_snap_receivers) {{
        snap_cut_w = lid_snap_w + 2 * body_snap_clearance;
        snap_cut_d = max(lid_snap_d + wall_front + 2 * body_snap_clearance, 0.1);
        snap_cut_h = lid_snap_h + 2 * body_snap_clearance + 0.2;
        // R9.2A3: gniazdo nie może dochodzić do samej górnej krawędzi BODY.
        // Zostawiamy min. 1.2 mm mostka materiału nad gniazdem; dodatkowe
        // 0.2 mm względem połowy wysokości zatrzasku daje realny podchwyt.
        snap_top_bridge = max(1.2, lid_snap_h / 2 + 0.2);
        snap_z = case_h - snap_top_bridge - snap_cut_h / 2;

        // przód / tył
        translate([0, -case_l / 2 + wall_front / 2, snap_z])
            cube([snap_cut_w, wall_front + lid_snap_d + 2 * body_snap_clearance, snap_cut_h], center=true);
        translate([0, case_l / 2 - wall_back / 2, snap_z])
            cube([snap_cut_w, wall_back + lid_snap_d + 2 * body_snap_clearance, snap_cut_h], center=true);

        // lewa / prawa
        translate([-case_w / 2 + wall_left / 2, 0, snap_z])
            cube([wall_left + lid_snap_d + 2 * body_snap_clearance, snap_cut_w, snap_cut_h], center=true);
        translate([case_w / 2 - wall_right / 2, 0, snap_z])
            cube([wall_right + lid_snap_d + 2 * body_snap_clearance, snap_cut_w, snap_cut_h], center=true);
    }}
}}

module post_at_position(x, y, slot_enabled=false, solid_enabled=false, clip_enabled=false) {{
    // FIX250M:
    // Słupki BODY muszą startować od WEWNĘTRZNEJ powierzchni dna, a nie od Z=0.
    // FIX251V:
    // Słupki prowadzące PCB nie potrzebują otworu pod śrubę. Tryb „ze szczeliną PCB”
    // zawsze jest pełnym słupkiem z nacięciem bocznym, a tryb „pełne bez otworu”
    // jest zwykłą podpórką bez wiercenia.
    // R9.15: stopka 0.1 mm wtapia słupek w dno (wcześniej stał na styk
    // płaszczyzną i w STL był osobną bryłą). Wymiary słupka bez zmian.
    translate([x, y, bottom - 0.05])
        cylinder(d = body_post_d, h = 0.1);
    translate([x, y, bottom]) {{
        if (slot_enabled)
            pcb_slot_post_param(body_post_d, body_post_h);
        else if (clip_enabled)
            pcb_clip_screw_post_param(body_post_d, body_post_h, body_post_hole_d, (y >= 0 ? 1 : -1));
        else if (solid_enabled)
            cylinder(d = body_post_d, h = body_post_h);
        else
            screw_post_param(body_post_d, body_post_h, body_post_hole_d);
    }}
}}

module body_posts_under_pcb() {{
    if (body_posts) {{
        if (post_manual) {{
            if (post_enabled_fl) post_at_position(post_fl_x, post_fl_y, post_fl_slot_enabled, post_fl_solid_enabled, post_fl_clip_enabled);
            if (post_enabled_fr) post_at_position(post_fr_x, post_fr_y, post_fr_slot_enabled, post_fr_solid_enabled, post_fr_clip_enabled);
            if (post_enabled_bl) post_at_position(post_bl_x, post_bl_y, post_bl_slot_enabled, post_bl_solid_enabled, post_bl_clip_enabled);
            if (post_enabled_br) post_at_position(post_br_x, post_br_y, post_br_slot_enabled, post_br_solid_enabled, post_br_clip_enabled);
        }} else {{
            if (post_enabled_fl) post_at_position(-auto_post_x, -auto_post_y, post_fl_slot_enabled, post_fl_solid_enabled);
            if (post_enabled_fr) post_at_position( auto_post_x, -auto_post_y, post_fr_slot_enabled, post_fr_solid_enabled);
            if (post_enabled_bl) post_at_position(-auto_post_x,  auto_post_y, post_bl_slot_enabled, post_bl_solid_enabled);
            if (post_enabled_br) post_at_position( auto_post_x,  auto_post_y, post_br_slot_enabled, post_br_solid_enabled);
        }}
    }}
}}

module internal_dividers() {{
    // FIX162: proste przegrody wewnętrzne / organizer.
    // Przegrody X biegną po osi Y i dzielą szerokość.
    // Przegrody Y biegną po osi X i dzielą długość.
    if (internal_dividers_enabled) {{
        div_x_count = max(floor(internal_dividers_x), 0);
        div_y_count = max(floor(internal_dividers_y), 0);
        div_th = max(internal_divider_th, 0.4);
        div_margin = max(internal_divider_margin, 0);
        div_floor = max(internal_divider_floor, 0);
        div_h = min(max(internal_divider_h, 0.4), max(case_h - bottom - div_floor, 0.4));
        usable_w = max(inner_w - 2 * div_margin, 0.1);
        usable_l = max(inner_l - 2 * div_margin, 0.1);
        zc = bottom + div_floor + div_h / 2;

        if (usable_w > div_th && usable_l > div_th && div_h > 0) {{
            if (div_x_count > 0) {{
                for (i = [1 : div_x_count]) {{
                    x_pos = inner_x - usable_w / 2 + i * usable_w / (div_x_count + 1);
                    translate([x_pos, inner_y, zc])
                        cube([div_th, usable_l, div_h], center=true);
                }}
            }}

            if (div_y_count > 0) {{
                for (j = [1 : div_y_count]) {{
                    y_pos = inner_y - usable_l / 2 + j * usable_l / (div_y_count + 1);
                    translate([inner_x, y_pos, zc])
                        cube([usable_w, div_th, div_h], center=true);
                }}
            }}
        }}
    }}
}}

module pcb_edge_holder_at(x, y, z, side="front") {{
    // FIX140: regulowany uchwyt krawedziowy PCB bez srub.
    len = max(pcb_edge_holder_len, 1);
    depth = max(pcb_edge_holder_depth, 1);
    slot_h = max(pcb_edge_holder_slot_h, 0.4);
    wall = max(pcb_edge_holder_wall, 0.4);
    lip = max(pcb_edge_holder_lip, 0.4);
    total_h = slot_h + 2 * wall;
    // R9.15: uchwyt nad dnem dostaje podporę do dna; wcześniej wisiał w powietrzu
    // (osobna bryła, druk tylko z podporami).
    support_h = z - bottom;

    if (side == "front" || side == "back") {{
        dir = side == "front" ? 1 : -1;
        if (support_h > 0.01)
            translate([x, y + dir * wall / 2, bottom - 0.02 + (support_h + 0.04) / 2])
                cube([len, wall, support_h + 0.04], center=true);
        translate([x, y + dir * depth / 2, z + wall / 2])
            cube([len, depth, wall], center=true);
        translate([x, y + dir * wall / 2, z + total_h / 2])
            cube([len, wall, total_h], center=true);
        translate([x, y + dir * lip / 2, z + wall + slot_h + wall / 2])
            cube([len, lip, wall], center=true);
    }} else {{
        dir = side == "left" ? 1 : -1;
        if (support_h > 0.01)
            translate([x + dir * wall / 2, y, bottom - 0.02 + (support_h + 0.04) / 2])
                cube([wall, len, support_h + 0.04], center=true);
        translate([x + dir * depth / 2, y, z + wall / 2])
            cube([depth, len, wall], center=true);
        translate([x + dir * wall / 2, y, z + total_h / 2])
            cube([wall, len, total_h], center=true);
        translate([x + dir * lip / 2, y, z + wall + slot_h + wall / 2])
            cube([lip, len, wall], center=true);
    }}
}}

module pcb_edge_holder() {{
    if (pcb_edge_holder_enabled) {{
        pcb_edge_holder_at(pcb_edge_holder_1_x, pcb_edge_holder_1_y, pcb_edge_holder_1_z, pcb_edge_holder_side);
        if (pcb_edge_holder_2_enabled) {{
            pcb_edge_holder_at(pcb_edge_holder_2_x, pcb_edge_holder_2_y, pcb_edge_holder_2_z, pcb_edge_holder_side);
        }}
    }}
}}


module panel_press_tab_positions(panel_x, panel_w, panel_h, panel_z, frame_margin) {{
    // FIX255A:
    // Wypustki muszą trafiać w pełny materiał ramki, nie w przelotowe wycięcie.
    // Dlatego X/Z liczymy na pasach ramki poza oknem: boczne paski albo narożniki.
    frame = max(frame_margin, 0.6);
    x_abs = max(panel_w / 2 - frame / 2, 0);
    z_abs = max(panel_h / 2 - frame / 2, 0);
    if (panel_press_tab_count <= 2) {{
        for (sx = [-1, 1])
            translate([panel_x + sx * x_abs, 0, panel_z])
                children();
    }} else {{
        for (sx = [-1, 1])
            for (sz = [-1, 1])
                translate([panel_x + sx * x_abs, 0, panel_z + sz * z_abs])
                    children();
    }}
}}

module panel_press_tabs(panel_w, panel_h, panel_z, is_back=false) {{
    // FIX255B:
    // Wypustki są elementem OSOBNEGO panelu STL.
    // Sam panel_plate() jest rysowany lokalnie wokół Z=0, więc NIE wolno dodawać
    // panel_z do pozycji wypustek. W FIX255A dwie dolne/górne wypustki były
    // przesunięte o Z panelu i wyglądały jak wiszące lub przyklejone w złej części.
    // panel_z zostaje parametrem zgodności, ale tutaj używamy lokalnego Z=0.
    if (panel_press_tabs_enabled && panel_press_tab_count > 0) {{
        frame = max(panel_body_cut_margin, panel_recess_frame_min);
        tab_w_eff = min(max(panel_press_tab_w, 0.4), max(frame - 2 * panel_press_tab_clearance, 0.4));
        tab_h_eff = min(max(panel_press_tab_h, 0.4), max(frame - 2 * panel_press_tab_clearance, 0.4));
        tab_d_eff = max(panel_press_tab_depth, 0.3);
        dir = is_back ? -1 : 1;
        panel_press_tab_positions(0, panel_w, panel_h, 0, frame)
            translate([0, dir * (panel_th / 2 + tab_d_eff / 2), 0])
                cube([tab_w_eff, tab_d_eff, tab_h_eff], center=true);
    }}
}}

module panel_press_tab_cuts(panel_x, panel_w, panel_h, panel_z, wall_y, wall_th, recess_depth_eff, is_back=false) {{
    // Gniazda w body pod wypustki wciskane.
    // Wycinane są tylko w ramce wokół okna panelu, więc nie wypadają w wycięciu DB9/USB.
    if (panel_press_tabs_enabled && panel_press_tab_count > 0) {{
        frame = max(panel_body_cut_margin, panel_recess_frame_min);
        tab_w_eff = min(max(panel_press_tab_w, 0.4), max(frame - 2 * panel_press_tab_clearance, 0.4));
        tab_h_eff = min(max(panel_press_tab_h, 0.4), max(frame - 2 * panel_press_tab_clearance, 0.4));
        slot_w = tab_w_eff + 2 * panel_press_tab_clearance;
        slot_h = tab_h_eff + 2 * panel_press_tab_clearance;
        // FIX267F:
        // Gniazdo musi przejść od dna zewnętrznego wpustu aż do wnętrza obudowy.
        // Poprzednio jego głębokość zależała głównie od wypustki. Przy ścianie
        // grubszej od około 2.4 mm mogła pozostać cienka warstwa materiału,
        // przez co w BODY/LID nie było widocznego otworu na wypustkę panelu.
        remaining_wall = max(wall_th - recess_depth_eff, 0.1);
        slot_d = max(remaining_wall + 0.6, panel_press_tab_depth + 0.6, 0.8);
        dir = is_back ? -1 : 1;
        // Start 0.15 mm przed dnem wpustu i koniec co najmniej 0.45 mm
        // za wewnętrzną powierzchnią ściany — pewne wycięcie po renderze CGAL.
        y_slot = wall_y + dir * (recess_depth_eff - 0.15 + slot_d / 2);
        panel_press_tab_positions(panel_x, panel_w, panel_h, panel_z, frame)
            translate([0, y_slot, 0])
                cube([slot_w, slot_d, slot_h], center=true);
    }}
}}



// W1746A: panel zintegrowany z FRONT/BACK. To NIE jest osobna płytka.
// Płytki odcisk lica + głębsza obwodowa linia dają wygląd panelu osadzonego
// w ścianie, ale wynik pozostaje jednym STL danej części obudowy.
module faux_panel_wall_cut(panel_x, panel_z, panel_w, panel_h, wall_th, is_back=false) {{
    face_d = min(max(panel_fake_inset, 0), max(wall_th - 0.20, 0));
    seam_w = min(max(panel_fake_seam_w, 0.10), max(min(panel_w, panel_h) / 4, 0.10));
    seam_extra = min(max(panel_fake_seam_depth, 0.05), max(wall_th - face_d - 0.10, 0.05));
    total_d = min(face_d + seam_extra, max(wall_th - 0.08, 0.05));
    y_face = is_back ? case_l / 2 - max(face_d,0.02) / 2 + 0.01 : -case_l / 2 + max(face_d,0.02) / 2 - 0.01;
    y_seam = is_back ? case_l / 2 - total_d / 2 + 0.01 : -case_l / 2 + total_d / 2 - 0.01;

    if (face_d > 0.001)
        translate([panel_x, y_face, panel_z])
            rotate([90,0,0])
                linear_extrude(height=face_d + 0.04, center=true)
                    case_rect_2d(panel_w, panel_h, panel_corner_r);

    if (total_d > 0.001)
        translate([panel_x, y_seam, panel_z])
            rotate([90,0,0])
                linear_extrude(height=total_d + 0.04, center=true)
                    difference() {{
                        case_rect_2d(panel_w + seam_w, panel_h + seam_w, panel_corner_r + seam_w/2);
                        case_rect_2d(max(panel_w - seam_w,0.20), max(panel_h - seam_w,0.20), max(panel_corner_r - seam_w/2,0.10));
                    }}
}}

module integrated_panel_wall_cuts() {{
    if (front_panel_enabled && front_panel_integrated)
        faux_panel_wall_cut(front_panel_x, front_panel_z, front_panel_w, front_panel_h, wall_front, false);
    if (back_panel_enabled && back_panel_integrated)
        faux_panel_wall_cut(back_panel_x, back_panel_z, back_panel_w, back_panel_h, wall_back, true);
}}

// W1746A1: panel scalony jest WŁASNOŚCIĄ BODY/dolnej połówki.
// Nie dzielimy go na wysokości shell_split_z. Jeżeli panel wychodzi ponad
// linię podziału, dolna połówka zachowuje pełny fragment ściany w obrysie
// panelu, a górna połówka dostaje dopasowane wybranie z luzem montażowym.
module integrated_panel_ownership_prism(panel_x, panel_z, panel_w, panel_h, wall_th, is_back=false, extra_clear=0) {{
    seam_border = max(panel_fake_seam_w / 2, 0.05);
    border = seam_border + max(extra_clear, 0);
    w_eff = max(panel_w + 2 * border, 0.2);
    h_eff = max(panel_h + 2 * border, 0.2);
    r_eff = max(panel_corner_r + border, 0.10);

    // Na zewnątrz zostawiamy duży zapas, żeby do BODY należały również
    // wypukłe detale/napisy panelu. Do wnętrza sięgamy tylko nieznacznie
    // za ścianę i strefę pióra, więc nie przechwytujemy wyposażenia wnętrza.
    outside_extra = max(panel_th + 4.0, 8.0);
    // W1746A5: zasięg do środka nie jest już stały. Musi objąć cały najwyższy
    // słupek/mostek/gniazdo należące do panelu, inaczej jego koniec zostaje
    // w half_upper jako osobna bryła zawieszona w powietrzu.
    inside_extra = max(
        is_back ? back_panel_integrated_inside_depth : front_panel_integrated_inside_depth,
        shell_joint_th + shell_joint_clearance + 0.8,
        1.2
    );
    depth = wall_th + outside_extra + inside_extra;
    y_center = is_back
        ? case_l / 2 + (outside_extra - wall_th - inside_extra) / 2
        : -case_l / 2 + (wall_th + inside_extra - outside_extra) / 2;

    translate([panel_x, y_center, panel_z])
        rotate([90,0,0])
            linear_extrude(height=depth, center=true)
                case_rect_2d(w_eff, h_eff, r_eff);
}}

module integrated_panel_lower_owner_clip(split_z) {{
    union() {{
        if (front_panel_enabled && front_panel_integrated)
            intersection() {{
                integrated_panel_ownership_prism(front_panel_x, front_panel_z, front_panel_w, front_panel_h, wall_front, false, 0);
                half_clip(split_z - half_cgal_fuse_eps, case_h);
            }}
        if (back_panel_enabled && back_panel_integrated)
            intersection() {{
                integrated_panel_ownership_prism(back_panel_x, back_panel_z, back_panel_w, back_panel_h, wall_back, true, 0);
                half_clip(split_z - half_cgal_fuse_eps, case_h);
            }}
    }}
}}

module integrated_panel_upper_clearance_cuts() {{
    if (front_panel_enabled && front_panel_integrated)
        integrated_panel_ownership_prism(
            front_panel_x, front_panel_z, front_panel_w, front_panel_h, wall_front, false,
            max(panel_fake_lid_clearance, 0.05)
        );
    if (back_panel_enabled && back_panel_integrated)
        // A50H15Z1: wracamy do normalnego luzu pseudo panel_back. Poprzednia próba
        // zmiany samego clearance nie dotyczyła krawędzi wskazanej przez użytkownika.
        integrated_panel_ownership_prism(
            back_panel_x, back_panel_z, back_panel_w, back_panel_h, wall_back, true,
            max(panel_fake_lid_clearance, 0.05)
        );
}}

module integrated_back_panel_lid_wall_bridge_solid(split_z, lid_plane_z) {{
    // A50H15Z2: poprawka WYŁĄCZNIE LID, dokładnie w płaszczyźnie ściany BACK.
    // Dolna krawędź ściany LID ma dochodzić dokładnie do górnej krawędzi
    // pseudo-panelu należącego do BODY. Nie wolno tu dodawać automatycznego
    // luzu panel_fake_lid_clearance: tworzył on widoczną poziomą szczelinę.
    // Czoła obu części są współpłaszczyznowe, a po złożeniu stykają się w Z.
    if (back_panel_enabled && back_panel_integrated) {{
        bridge_h_nominal = 5.00;
        panel_top_z = back_panel_z + back_panel_h/2;
        // A50H15Z17: po próbie FDM panel potrzebuje 0.50 mm wolnego miejsca
        // nad górną krawędzią. Usuwa to mały schodek dociskający panel.
        back_panel_lid_top_clear = 0.50;
        bridge_z0 = panel_top_z + back_panel_lid_top_clear;
        bridge_z1 = min(bridge_z0 + bridge_h_nominal, lid_plane_z + 0.30);
        bridge_h = max(bridge_z1 - bridge_z0, 0.20);
        bridge_z = bridge_z0 + bridge_h/2;

        // A50H15Z18: po realnym złożeniu ujawnił się schodek od WEWNĘTRZNEJ
        // strony tego pasa. Pas jest dodawany po głównych wycięciach, dlatego
        // samo powiększenie lid_back_panel_inward_clearance_cut() nie mogło go
        // usunąć. Zachowujemy niezmienione zewnętrzne czoło BACK, natomiast
        // cofamy wewnętrzne lico pasa o pełne 0.50 mm.
        bridge_inner_trim = 0.50;
        bridge_wall_th = max(wall_back - bridge_inner_trim, 0.80);
        // A50H15Z3: naddatek zespolenia wolno kierować tylko do wnętrza.
        // Zewnętrzne czoło BACK musi pozostać dokładnie na Y=case_l/2,
        // tak jak czoło pseudo-panelu BODY. Poprzednie centryczne +2*fuse_y
        // wysuwało LID o 0.08 mm na zewnątrz i tworzyło widoczny schodek.
        bridge_y = case_l/2 - bridge_wall_th/2;

        difference() {{
            // A50H15Z5: odtwarzamy wycinek PRAWDZIWEJ skorupy, a nie kończący
            // się prostokąt. Intersection przejmuje dokładny promień obu
            // narożników z case_box(), więc znika schodek LEFT/RIGHT.
            intersection() {{
                difference() {{
                    case_box(case_w, case_l, case_h, corner_r);
                    translate([inner_x, inner_y, -0.10])
                        case_box(
                            inner_w,
                            inner_l,
                            case_h + 0.20,
                            max(corner_r - max_wall, 0.1)
                        );
                }}
                translate([0, bridge_y, bridge_z])
                    cube([case_w + 0.40, bridge_wall_th, bridge_h], center=true);
            }}
            // Zachowujemy rzeczywiste otwory i napisy ściany BACK.
            {params["body_holes_scad"]}
            {params["body_text_cut_scad"]}
        }}
    }}
}}

// W1746B3I: strefa ochronna słupków TFT przed głębokim wycięciem ownership
// scalonego FRONT/BACK. Wycięcie panelu może sięgać kilka mm do środka, bo musi
// usunąć osierocone elementy należące do dolnego BODY. Nie może jednak wycinać
// niezależnych słupków mocowania TFT dodawanych później do górnej połówki.
module lid_display_posts_integrated_clearance_keepout(lid_plane_z) {{
    if (lid_display_enabled && lid_display_posts_enabled) {{
        bridge_overlap = min(max(lid_th * 0.25, 0.25), 0.8);
        keepout_eps = 0.04;
        for (sx = [-1, 1]) {{
            for (sy = [-1, 1]) {{
                translate([
                    lid_display_posts_x + sx * lid_display_screw_spacing_x / 2,
                    lid_display_posts_y + sy * lid_display_screw_spacing_y / 2,
                    lid_plane_z - lid_display_post_h - keepout_eps
                ])
                    cylinder(
                        d = lid_display_post_d + 2 * keepout_eps,
                        h = lid_display_post_h + bridge_overlap + 2 * keepout_eps
                    );
            }}
        }}
    }}
}}

module panel_recess_cuts() {{
    // FIX69:
    // Tryb wsuwany i wpuszczany od srodka robia tylko mniejsze okno w sciance.
    // Pelny zewnetrzny wpust jest robiony tylko dla trybu "wpuszczany od przodu".
    // FIX134: wyciecia paneli przycinane do Z 0..case_h, zeby nie wychodzily pod obudowe.
    if (front_panel_enabled && !front_panel_integrated) {{
        if (front_panel_slide_top) {{
            front_left_w_eff = front_slide_left_rail ? front_slide_left_rail_w : 0;
            front_right_w_eff = front_slide_right_rail ? front_slide_right_rail_w : 0;
            // FIX238ZY: widoczne wycięcie ściany w trybie wsuwanym musi wynikać
            // z AKTUALNEGO panelu, nie ze starych wymiarów kieszeni.
            // Dzięki temu po przesunięciu panelu do góry albo po zwężeniu panelu
            // dolna część ściany jest odbudowana, a wycięcie nie zostaje po staremu.
            front_panel_bottom_eff = max(front_panel_z - front_panel_h / 2, 0);
            front_window_w = max(front_panel_w - front_left_w_eff - front_right_w_eff, 1);
            front_window_h_raw = max(front_panel_h - max(front_left_w_eff, front_right_w_eff), 1);
            front_window_low = max(bottom + front_panel_bottom_eff, bottom);
            front_pocket_top_limit = max(bottom + 0.1, case_h - panel_lid_rim_clear_h);
            front_window_high = min(front_window_low + front_window_h_raw, front_pocket_top_limit);
            front_window_h = max(front_window_high - front_window_low, 0.01);
            front_window_z = front_window_low + front_window_h / 2;
            front_window_x = front_panel_x + (front_left_w_eff - front_right_w_eff) / 2;

            translate([front_window_x, -case_l / 2 + wall_front / 2, front_window_z])
                rotate([90, 0, 0])
                    linear_extrude(height=wall_front + 0.8, center=true)
                        case_rect_2d(front_window_w, front_window_h, max(panel_corner_r - max(front_left_w_eff, front_right_w_eff), 0.1));
        }} else if (front_panel_inside) {{
            // FIX238ZX: panel wpuszczany od środka nie może używać wymiarów kieszeni wsuwanej.
            // Okno w ściance liczymy od pozycji i wymiarów właściwego panelu.
            front_inside_window_w = max(front_panel_w - 2 * panel_body_cut_margin, 1);
            front_inside_window_h_raw = max(front_panel_h - 2 * panel_body_cut_margin, 1);
            front_inside_window_h = z_clip_h_panel_bottom(front_panel_z, front_inside_window_h_raw);
            front_inside_window_z = z_clip_center_panel_bottom(front_panel_z, front_inside_window_h_raw);

            translate([front_panel_x, -case_l / 2 + wall_front / 2, front_inside_window_z])
                rotate([90, 0, 0])
                    linear_extrude(height=wall_front + 0.8, center=true)
                        case_rect_2d(front_inside_window_w, front_inside_window_h, max(panel_corner_r - panel_body_cut_margin, 0.1));
        }} else {{
            front_recess_h_raw = front_panel_h + 2 * panel_clearance;
            front_recess_h = z_clip_h_panel_bottom(front_panel_z, front_recess_h_raw);
            front_recess_z = z_clip_center_panel_bottom(front_panel_z, front_recess_h_raw);

            // FIX254K: dodatkowe pogłębienie wpustu 0.15 mm, żeby po wydruku panel nie wystawał.
            front_recess_depth_eff = min(panel_recess_depth + panel_recess_sink_extra, max(wall_front - panel_recess_keep_wall, 0.1));
            // FIX252G:
            // Panel "wpuszczany od przodu" potrzebuje DWÓCH operacji:
            // 1) płytkie zewnętrzne wgłębienie pod grubość panelu,
            // 2) przelotowe okno za panelem, żeby złącza/otwory panelu miały przejście do wnętrza.
            // Nie dodajemy przy tym żadnych wewnętrznych szyn ani belek.
            translate([front_panel_x, -case_l / 2 + front_recess_depth_eff / 2, front_recess_z])
                rotate([90, 0, 0])
                    linear_extrude(height=front_recess_depth_eff + 0.04, center=true)
                        case_rect_2d(
                            front_panel_w + 2 * panel_clearance,
                            front_recess_h,
                            max(panel_corner_r + panel_clearance, 0.1)
                        );

            front_body_cut_margin_eff = max(panel_body_cut_margin, panel_recess_frame_min);
            // FIX255A: gniazda wciskanych wypustek wyłącznie w ramce, poza przelotowym oknem.
            panel_press_tab_cuts(front_panel_x, front_panel_w, front_panel_h, front_panel_z, -case_l / 2, wall_front, front_recess_depth_eff, false);
            front_through_w = max(front_panel_w - 2 * front_body_cut_margin_eff, 1);
            front_through_h_raw = max(front_panel_h - 2 * front_body_cut_margin_eff, 1);
            front_through_h = z_clip_h_panel_bottom(front_panel_z, front_through_h_raw);
            front_through_z = z_clip_center_panel_bottom(front_panel_z, front_through_h_raw);
            translate([front_panel_x, -case_l / 2 + wall_front / 2, front_through_z])
                rotate([90, 0, 0])
                    linear_extrude(height=wall_front + 0.8, center=true)
                        case_rect_2d(
                            front_through_w,
                            front_through_h,
                            max(panel_corner_r - front_body_cut_margin_eff, 0.1)
                        );
        }}
    }}

    if (back_panel_enabled && !back_panel_integrated) {{
        if (back_panel_slide_top) {{
            back_left_w_eff = back_slide_left_rail ? back_slide_left_rail_w : 0;
            back_right_w_eff = back_slide_right_rail ? back_slide_right_rail_w : 0;
            // FIX238ZY: wycięcie ściany pod panel wsuwany liczymy od aktualnego panelu.
            back_panel_bottom_eff = max(back_panel_z - back_panel_h / 2, 0);
            back_window_w = max(back_panel_w - back_left_w_eff - back_right_w_eff, 1);
            back_window_h_raw = max(back_panel_h - max(back_left_w_eff, back_right_w_eff), 1);
            back_window_low = max(bottom + back_panel_bottom_eff, bottom);
            back_pocket_top_limit = max(bottom + 0.1, case_h - panel_lid_rim_clear_h);
            back_window_high = min(back_window_low + back_window_h_raw, back_pocket_top_limit);
            back_window_h = max(back_window_high - back_window_low, 0.01);
            back_window_z = back_window_low + back_window_h / 2;
            back_window_x = back_panel_x + (back_left_w_eff - back_right_w_eff) / 2;

            translate([back_window_x, case_l / 2 - wall_back / 2, back_window_z])
                rotate([90, 0, 0])
                    linear_extrude(height=wall_back + 0.8, center=true)
                        case_rect_2d(back_window_w, back_window_h, max(panel_corner_r - max(back_left_w_eff, back_right_w_eff), 0.1));
        }} else if (back_panel_inside) {{
            // FIX238ZX: panel wpuszczany od środka nie może używać wymiarów kieszeni wsuwanej.
            // Okno w ściance liczymy od pozycji i wymiarów właściwego panelu.
            back_inside_window_w = max(back_panel_w - 2 * panel_body_cut_margin, 1);
            back_inside_window_h_raw = max(back_panel_h - 2 * panel_body_cut_margin, 1);
            back_inside_window_h = z_clip_h_panel_bottom(back_panel_z, back_inside_window_h_raw);
            back_inside_window_z = z_clip_center_panel_bottom(back_panel_z, back_inside_window_h_raw);

            translate([back_panel_x, case_l / 2 - wall_back / 2, back_inside_window_z])
                rotate([90, 0, 0])
                    linear_extrude(height=wall_back + 0.8, center=true)
                        case_rect_2d(back_inside_window_w, back_inside_window_h, max(panel_corner_r - panel_body_cut_margin, 0.1));
        }} else {{
            back_recess_h_raw = back_panel_h + 2 * panel_clearance;
            back_recess_h = z_clip_h_panel_bottom(back_panel_z, back_recess_h_raw);
            back_recess_z = z_clip_center_panel_bottom(back_panel_z, back_recess_h_raw);

            // FIX254K: dodatkowe pogłębienie wpustu 0.15 mm, żeby po wydruku panel nie wystawał.
            back_recess_depth_eff = min(panel_recess_depth + panel_recess_sink_extra, max(wall_back - panel_recess_keep_wall, 0.1));
            // FIX252G:
            // Jak dla FRONT: zewnętrzne płytkie wgłębienie + przelotowe okno za panelem.
            // Dzięki temu panel siedzi w gnieździe, ale złącze na panelu nie trafia w pełną ściankę.
            translate([back_panel_x, case_l / 2 - back_recess_depth_eff / 2, back_recess_z])
                rotate([90, 0, 0])
                    linear_extrude(height=back_recess_depth_eff + 0.04, center=true)
                        case_rect_2d(
                            back_panel_w + 2 * panel_clearance,
                            back_recess_h,
                            max(panel_corner_r + panel_clearance, 0.1)
                        );

            back_body_cut_margin_eff = max(panel_body_cut_margin, panel_recess_frame_min);
            // FIX255A: gniazda wciskanych wypustek wyłącznie w ramce, poza przelotowym oknem.
            panel_press_tab_cuts(back_panel_x, back_panel_w, back_panel_h, back_panel_z, case_l / 2, wall_back, back_recess_depth_eff, true);
            back_through_w = max(back_panel_w - 2 * back_body_cut_margin_eff, 1);
            back_through_h_raw = max(back_panel_h - 2 * back_body_cut_margin_eff, 1);
            back_through_h = z_clip_h_panel_bottom(back_panel_z, back_through_h_raw);
            back_through_z = z_clip_center_panel_bottom(back_panel_z, back_through_h_raw);
            translate([back_panel_x, case_l / 2 - wall_back / 2, back_through_z])
                rotate([90, 0, 0])
                    linear_extrude(height=wall_back + 0.8, center=true)
                        case_rect_2d(
                            back_through_w,
                            back_through_h,
                            max(panel_corner_r - back_body_cut_margin_eff, 0.1)
                        );
        }}
    }}
}}

module panel_back_clearance_cuts() {{
    // FIX252C:
    // FIX252G:
    // Tryb "wpuszczany od przodu" ma mieć płytkie gniazdo ORAZ przelotowe okno.
    // Obie operacje są teraz wykonywane w panel_recess_cuts(), bez szyn i belek.
    // Ten moduł nadal nic nie dodaje, żeby nie powstawały wewnętrzne belki.
    //
    // Szyny/prowadnice pozostaja w panel_side_rails() wylacznie dla:
    // - "wsuwany od gory",
    // - "wpuszczany od srodka".
    // Samo wglebienie zewnetrzne robi panel_recess_cuts().
}}

module panel_hidden_side_channel_cuts() {{
    // FIX69: kieszenie i wewnetrzne dociski sa dodawane jako bryly,
    // nie jako wyciecia w widocznym froncie.
}}




module battery_lipo_hatch_dims() {{
    // tylko do dokumentacji w SCAD
}}

module battery_lipo_hatch_cut() {{
    // FIX274V: prosta, cienka klapka LiPo bez środkowego pogrubienia.
    // Gniazdo ma tylko niewielki obrys większy od otworu serwisowego.
    if (battery_lipo_enabled && battery_lipo_hatch_enabled) {{
        cut_w = max(battery_lipo_w + 2 * battery_lipo_hatch_margin, 4);
        cut_l = max(battery_lipo_l + 2 * battery_lipo_hatch_margin, 4);
        cover_th = min(max(battery_lipo_hatch_cover_th, 0.6), 1.0);
        screw_d = max(battery_lipo_hatch_screw_d, 1.0);
        head_d = battery_lipo_hatch_screw_enabled ? max(screw_d * 2.0, 4.2) : 0;
        side_overlap = 1.5;
        end_extension = battery_lipo_hatch_screw_enabled ? head_d / 2 + 1.0 : 1.5;
        cover_w = cut_w + 2 * side_overlap;
        cover_l = cut_l + 2 * end_extension;

        // Płytkie gniazdo od spodu pod płaską płytkę 0.6–1.0 mm.
        translate([battery_lipo_x, battery_lipo_y, cover_th / 2 - 0.05])
            cube([cover_w + 0.25, cover_l + 0.25, cover_th + 0.12], center=true);

        // Otwór serwisowy pozostaje mniejszy od klapki, tworząc wąskie oparcie.
        translate([battery_lipo_x, battery_lipo_y, bottom / 2 + cover_th / 2])
            cube([cut_w, cut_l, max(bottom - cover_th, 0.2) + 0.35], center=true);
    }}
}}


module battery_lipo_print_membrane() {{
    // FIX269Y: opcjonalna membrana technologiczna zamykająca wyrwę pod wnęką LiPo.
    // Jest dodawana po operacji difference(), więc nie zostaje wycięta razem z otworem klapki.
    // Po wydruku można ją łatwo przebić lub wyciąć.
    if (battery_lipo_enabled && battery_lipo_hatch_enabled && battery_lipo_print_membrane_enabled) {{
        cut_w = max(battery_lipo_w + 2 * battery_lipo_hatch_margin, 4);
        cut_l = max(battery_lipo_l + 2 * battery_lipo_hatch_margin, 4);
        screw_d = max(battery_lipo_hatch_screw_d, 1.0);
        head_d = battery_lipo_hatch_screw_enabled ? max(screw_d * 2.0, 4.2) : 0;
        side_overlap = 1.5;
        end_extension = battery_lipo_hatch_screw_enabled ? head_d / 2 + 1.0 : 1.5;
        cover_w = cut_w + 2 * side_overlap;
        cover_l = cut_l + 2 * end_extension;
        membrane_th = min(max(battery_lipo_print_membrane_th, 0.20), 0.6);
        // FIX270F: membrana ma dokładnie obrys zewnętrznej płytki klapki.
        // Zakrywa całe gniazdo klapki i pełny otwór wnęki, a jednocześnie licuje z dnem BODY.
        // FIX270H: minimalna grubość 0.20 mm odpowiada typowej pierwszej warstwie slicera.
        // Zajmuje zakres Z≈0..membrane_th, z technicznym wtopieniem 0.02 mm w obudowę.
        // R9.15: gniazdo klapki jest o 0.25 mm większe od płytki, więc membrana
        // o obrysie płytki leżała w nim z luzem jako osobna bryła. Teraz zachodzi
        // 0.05 mm na ścianki gniazda z każdej strony.
        translate([battery_lipo_x, battery_lipo_y, membrane_th / 2 - 0.02])
            cube([cover_w + 0.35, cover_l + 0.35, membrane_th + 0.04], center=true);
    }}
}}

module battery_bottom_cover() {{
    // FIX274V: osobna klapka LiPo jest prostą płytką bez języka i bez pogrubienia.
    // Maksymalna grubość 1.0 mm, dwa otwory z pogłębieniem stożkowym od strony zewnętrznej.
    if (battery_lipo_enabled && battery_lipo_hatch_enabled) {{
        cut_w = max(battery_lipo_w + 2 * battery_lipo_hatch_margin, 4);
        cut_l = max(battery_lipo_l + 2 * battery_lipo_hatch_margin, 4);
        cover_th = min(max(battery_lipo_hatch_cover_th, 0.6), 1.0);
        screw_d = max(battery_lipo_hatch_screw_d, 1.0);
        head_d = max(screw_d * 2.0, 4.2);
        side_overlap = 1.5;
        end_extension = battery_lipo_hatch_screw_enabled ? head_d / 2 + 1.0 : 1.5;
        cover_w = cut_w + 2 * side_overlap;
        cover_l = cut_l + 2 * end_extension;
        screw_y = cut_l / 2 + end_extension / 2;
        recess_h = min(0.55, max(cover_th - 0.25, 0.20));

        difference() {{
            // Jednolita płaska płytka — bez środkowej grubszej części i bez języka centrującego.
            translate([0, 0, cover_th / 2])
                cube([cover_w, cover_l, cover_th], center=true);

            if (battery_lipo_hatch_screw_enabled) {{
                for (sy = [-1, 1]) {{
                    // Otwór przelotowy.
                    translate([0, sy * screw_y, -0.2])
                        cylinder(d=screw_d, h=cover_th + 0.4);
                    // Płytkie pogłębienie stożkowe od zewnętrznej strony klapki.
                    translate([0, sy * screw_y, -0.01])
                        cylinder(d1=head_d, d2=screw_d, h=recess_h + 0.02);
                }}
            }}
        }}
    }} else {{
        cube([20, 12, 1], center=true);
    }}
}}

module pcb_board_preview() {{
    // FIX262: referencyjny podgląd PCB i strefy elementów nad płytką.
    // Modyfikator % sprawia, że bryły są widoczne w OpenSCAD,
    // ale nie uczestniczą w CSG i nigdy nie trafiają do eksportowanego STL.
    if (pcb_board_enabled) {{
        // FIX270A: laminat jest podparty na PCB Z. Elementy dolne i górne
        // są pokazane osobno, aby kontrola LiPo/LID odpowiadała rzeczywistości.
        if (pcb_components_bottom_h > 0)
            %color([0.10, 0.42, 0.78, 0.32])
                translate([pcb_board_x, pcb_board_y, pcb_board_z - pcb_components_bottom_h / 2])
                    cube([pcb_board_w, pcb_board_l, pcb_components_bottom_h], center=true);

        %color([0.0, 0.55, 0.18, 0.72])
            translate([pcb_board_x, pcb_board_y, pcb_board_z + pcb_board_th / 2])
                cube([pcb_board_w, pcb_board_l, pcb_board_th], center=true);

        if (pcb_components_top_h > 0)
            %color([0.95, 0.55, 0.05, 0.30])
                translate([pcb_board_x, pcb_board_y, pcb_board_z + pcb_board_th + pcb_components_top_h / 2])
                    cube([pcb_board_w, pcb_board_l, pcb_components_top_h], center=true);

        // Cienki ciemniejszy obrys górnej powierzchni laminatu.
        %color([0.0, 0.25, 0.08, 0.92])
            translate([pcb_board_x, pcb_board_y, pcb_board_z + pcb_board_th + 0.03])
                linear_extrude(height=0.08)
                    offset(r=0.15)
                        square([pcb_board_w, pcb_board_l], center=true);

        // Dodatkowa strefa bezpieczeństwa nad rzeczywistymi elementami górnymi.
        zone_h = max(pcb_zone_top_h + pcb_zone_top_margin, 0);
        if (pcb_zone_top_enabled && zone_h > 0)
            %color([1.0, 0.42, 0.05, 0.20])
                translate([pcb_board_x, pcb_board_y,
                           pcb_board_z + pcb_board_th + pcb_components_top_h + zone_h / 2])
                    cube([pcb_board_w, pcb_board_l, zone_h], center=true);
    }}
}}

module battery_lipo_pocket_holder() {{
    // FIX259F:
    // Wnęka LiPo jako niska, wpuszczona komora w dnie:
    // - cienkie ściany dookoła,
    // - cienki "sufit" od strony PCB,
    // - otwarta od spodu pod klapkę,
    // - bez dużego pełnego bloku w środku obudowy.
    if (battery_lipo_enabled && battery_lipo_pocket_enabled) {{
        pocket_wall = max(battery_lipo_pocket_wall, 3.0);
        pocket_gap = max(battery_lipo_pocket_gap, 0);
        pocket_h_user = max(battery_lipo_pocket_h, 1.0);
        inner_w = max(battery_lipo_w + 2 * pocket_gap, 1);
        inner_l = max(battery_lipo_l + 2 * pocket_gap, 1);
        outer_w = inner_w + 2 * pocket_wall;
        outer_l = inner_l + 2 * pocket_wall;

        roof_th = min(max(0.8, pocket_wall * 0.65), 1.4);
        battery_space_h = max(battery_lipo_h + pocket_gap, 1.0);
        pocket_total_h = max(min(pocket_h_user, battery_space_h + roof_th + 0.6), battery_space_h + roof_th);
        // FIX267D: gdy klapka dolna jest aktywna, gniazdo pod klapkę jest
        // frezowane od Z=0 do cover_th. Ściany/ramka wnęki nie mogą ponownie
        // wypełniać tego podfrezowania, bo wtedy klapka opiera się o ramkę
        // i nie licuje ze spodem BODY. Skracamy więc dolną część ramki dokładnie
        // do górnego poziomu gniazda klapki. Górny poziom wnęki i sufit pozostają
        // bez zmian, więc przestrzeń dla LiPo oraz PCB Z nie są naruszane.
        hatch_recess_h = (battery_lipo_hatch_enabled)
            ? min(max(battery_lipo_hatch_cover_th, 0.6), max(bottom - 0.35, 0.6))
            : 0;
        z0 = min(hatch_recess_h, max(pocket_total_h - roof_th - 0.2, 0));
        z1 = pocket_total_h;
        zc = (z0 + z1) / 2;
        roof_zc = z1 - roof_th / 2;
        wall_h = max(z1 - z0, 0.2);

        // FIX267F: wszystkie cztery ścianki muszą być w tej samej operacji
        // difference(). Wcześniej otwory LEFT/RIGHT odejmowano tylko od
        // krótkich ścian FRONT/BACK, podczas gdy właściwe ściany boczne
        // LEFT/RIGHT były tworzone poza difference(), więc pozostawały pełne.
        difference() {{
            union() {{
                // Dwie długie ściany LEFT/RIGHT.
                translate([battery_lipo_x - inner_w / 2 - pocket_wall / 2, battery_lipo_y, zc])
                    cube([pocket_wall, outer_l, wall_h], center=true);
                translate([battery_lipo_x + inner_w / 2 + pocket_wall / 2, battery_lipo_y, zc])
                    cube([pocket_wall, outer_l, wall_h], center=true);

                // Dwie krótkie ściany FRONT/BACK.
                translate([battery_lipo_x, battery_lipo_y - inner_l / 2 - pocket_wall / 2, zc])
                    cube([inner_w, pocket_wall, wall_h], center=true);
                translate([battery_lipo_x, battery_lipo_y + inner_l / 2 + pocket_wall / 2, zc])
                    cube([inner_w, pocket_wall, wall_h], center=true);
            }}

            // Otwory przewodów w wybranej krótkiej/długiej ściance.
            if (battery_lipo_pocket_wire_holes) {{
                hole_d = max(battery_lipo_pocket_wire_hole_d, 0.8);
                half_span_x = min(max(battery_lipo_pocket_wire_hole_spacing / 2, 0), max(inner_w / 2 - hole_d / 2 - 0.6, 0));
                half_span_y = min(max(battery_lipo_pocket_wire_hole_spacing / 2, 0), max(inner_l / 2 - hole_d / 2 - 0.6, 0));
                hole_z = min(max(z0 + battery_space_h * 0.55, hole_d / 2 + 0.6), z1 - roof_th - hole_d / 2 - 0.2);

                // FIX259G: tylko boki LEFT/RIGHT, aby nie kolidować ze śrubami klapki na FRONT/BACK.
                if (battery_lipo_pocket_wire_right) {{
                    for (sy = [-1, 1])
                        translate([battery_lipo_x + inner_w / 2 + pocket_wall / 2, battery_lipo_y + sy * half_span_y, hole_z])
                            rotate([0, 90, 0]) cylinder(d=hole_d, h=pocket_wall + 1.0, center=true);
                }} else {{
                    for (sy = [-1, 1])
                        translate([battery_lipo_x - inner_w / 2 - pocket_wall / 2, battery_lipo_y + sy * half_span_y, hole_z])
                            rotate([0, 90, 0]) cylinder(d=hole_d, h=pocket_wall + 1.0, center=true);
                }}
            }}
        }}

        // Cienki sufit od strony PCB — tylko płytka, nie pełny blok.
        translate([battery_lipo_x, battery_lipo_y, roof_zc])
            cube([inner_w, inner_l, roof_th], center=true);
    }}
}}

module battery_lipo_hatch_screw_cuts() {{
    // FIX274V: dwa otwory śrub dopasowane do krótszej, płaskiej klapki.
    if (battery_lipo_enabled && battery_lipo_hatch_enabled && battery_lipo_hatch_screw_enabled) {{
        cut_l = max(battery_lipo_l + 2 * battery_lipo_hatch_margin, 4);
        screw_d = max(battery_lipo_hatch_screw_d, 1.0);
        head_d = max(screw_d * 2.0, 4.2);
        end_extension = head_d / 2 + 1.0;
        screw_y = cut_l / 2 + end_extension / 2;
        for (sy = [-1, 1])
            translate([battery_lipo_x, battery_lipo_y + sy * screw_y, -0.2])
                cylinder(d=screw_d, h=bottom + battery_lipo_pocket_h + 4, center=false);
    }}
}}

module battery_lipo_hatch_screw_receivers() {{
    // FIX274V: tulejki śrub są przesunięte do nowych otworów cienkiej płytki.
    if (battery_lipo_enabled && battery_lipo_hatch_enabled && battery_lipo_hatch_screw_enabled) {{
        cut_l = max(battery_lipo_l + 2 * battery_lipo_hatch_margin, 4);
        screw_d = max(battery_lipo_hatch_screw_d, 1.0);
        head_d = max(screw_d * 2.0, 4.2);
        end_extension = head_d / 2 + 1.0;
        boss_d = max(screw_d + 3.0, 5.0);
        cover_th = min(max(battery_lipo_hatch_cover_th, 0.6), 1.0);
        boss_h_nominal = max(min(bottom + 2.0, battery_lipo_pocket_h), cover_th + 1.6);
        boss_h = max(boss_h_nominal - cover_th, 1.2);
        screw_y = cut_l / 2 + end_extension / 2;

        for (sy = [-1, 1])
            translate([battery_lipo_x, battery_lipo_y + sy * screw_y, cover_th + boss_h / 2])
                difference() {{
                    cylinder(d=boss_d, h=boss_h, center=true);
                    translate([0, 0, -0.2])
                        cylinder(d=screw_d, h=boss_h + 0.4, center=true);
                }}
    }}
}}

module battery_lipo_retention_tray() {{
    // FIX258C:
    // Niska ramka/trzymanie płaskiego LiPo na dnie body,
    // kanał przewodów oraz opcjonalne górne łapki trzymające krawędzie pakietu.
    if (battery_lipo_enabled && battery_lipo_tray_enabled && !battery_lipo_pocket_enabled) {{
        tray_wall = max(battery_lipo_tray_wall, 0.4);
        tray_h = max(battery_lipo_tray_h, 0.4);
        tray_gap = max(battery_lipo_tray_gap, 0);
        tray_w = max(battery_lipo_w + 2 * tray_gap, 1);
        tray_l = max(battery_lipo_l + 2 * tray_gap, 1);
        zc = bottom + tray_h / 2;

        wire_w = max(battery_lipo_wire_channel_w, 1);
        wire_l = max(battery_lipo_wire_channel_l, 1);

        // Boczne prowadnice wzdłuż Y.
        side_seg_l = max((tray_l - wire_w) / 2, 1);
        if (battery_lipo_wire_channel && battery_lipo_wire_left) {{
            for (sy = [-1, 1])
                translate([battery_lipo_x - tray_w / 2 - tray_wall / 2, battery_lipo_y + sy * (wire_w / 2 + side_seg_l / 2), zc])
                    cube([tray_wall, side_seg_l, tray_h], center=true);
        }} else {{
            translate([battery_lipo_x - tray_w / 2 - tray_wall / 2, battery_lipo_y, zc])
                cube([tray_wall, tray_l, tray_h], center=true);
        }}

        if (battery_lipo_wire_channel && battery_lipo_wire_right) {{
            for (sy = [-1, 1])
                translate([battery_lipo_x + tray_w / 2 + tray_wall / 2, battery_lipo_y + sy * (wire_w / 2 + side_seg_l / 2), zc])
                    cube([tray_wall, side_seg_l, tray_h], center=true);
        }} else {{
            translate([battery_lipo_x + tray_w / 2 + tray_wall / 2, battery_lipo_y, zc])
                cube([tray_wall, tray_l, tray_h], center=true);
        }}

        // Stopery z przodu/tyłu z przerwą na przewody.
        if (battery_lipo_tray_end_stops) {{
            front_gap = (battery_lipo_wire_channel && battery_lipo_wire_front) ? min(max(wire_w, 2), tray_w - 2) : max(tray_w * 0.10, 2);
            back_gap  = (battery_lipo_wire_channel && battery_lipo_wire_back)  ? min(max(wire_w, 2), tray_w - 2) : max(tray_w * 0.10, 2);

            front_seg_w = max((tray_w - front_gap) / 2, 1);
            back_seg_w = max((tray_w - back_gap) / 2, 1);

            for (sx = [-1, 1]) {{
                translate([battery_lipo_x + sx * (front_gap / 2 + front_seg_w / 2), battery_lipo_y - tray_l / 2 - tray_wall / 2, zc])
                    cube([front_seg_w, tray_wall, tray_h], center=true);
                translate([battery_lipo_x + sx * (back_gap / 2 + back_seg_w / 2), battery_lipo_y + tray_l / 2 + tray_wall / 2, zc])
                    cube([back_seg_w, tray_wall, tray_h], center=true);
            }}
        }}

        // Górne łapki przytrzymujące pakiet za krawędzie.
        // Nie dociskają całej baterii — łapią tylko krótkie odcinki przy narożach.
        if (battery_lipo_top_clips_enabled) {{
            clip_w = max(battery_lipo_top_clip_w, 2);
            clip_d = max(battery_lipo_top_clip_d, 2);
            clip_th = max(battery_lipo_top_clip_th, 0.4);
            clip_gap_z = max(battery_lipo_top_clip_z_gap, 0);
            clip_h = max(battery_lipo_h + clip_gap_z + clip_th, tray_h);
            clip_zc = bottom + clip_h / 2;
            lip_zc = bottom + battery_lipo_h + clip_gap_z + clip_th / 2;
            lip_overlap = min(max(clip_w, 2), max(tray_w / 2 - 1, 2));

            for (sx = [-1, 1])
                for (sy = [-1, 1])
                    if (!(
                        (battery_lipo_wire_channel && battery_lipo_wire_left && sx < 0) ||
                        (battery_lipo_wire_channel && battery_lipo_wire_right && sx > 0) ||
                        (battery_lipo_wire_channel && battery_lipo_wire_front && sy < 0) ||
                        (battery_lipo_wire_channel && battery_lipo_wire_back && sy > 0)
                    )) {{
                        // Pionowy narożny wspornik łapki.
                        translate([battery_lipo_x + sx * (tray_w / 2 + tray_wall / 2), battery_lipo_y + sy * (tray_l / 2 - clip_d / 2), clip_zc])
                            cube([tray_wall, clip_d, clip_h], center=true);
                        // Warga nad krawędzią baterii, skierowana do środka.
                        translate([battery_lipo_x + sx * (tray_w / 2 - lip_overlap / 2), battery_lipo_y + sy * (tray_l / 2 - clip_d / 2), lip_zc])
                            cube([lip_overlap, clip_d, clip_th], center=true);
                    }}
        }}
    }}
}}

module panel_front_recess_support(panel_x, panel_w, panel_h, panel_z, outer_y, direction=1, near_pcb=false, center_relief_w=0) {{
    // FIX238ZX: oparcie dla panelu wpuszczanego od przodu.
    // FIX251S: tryb „Panel blisko PCB / wolny środek” musi działać także
    // dla panelu wpuszczanego od przodu, bo to jest domyślny tryb kreatora.
    // W FIX251R rozcinane były szyny trybu wsuwanego/inside, ale nie klasyczna
    // górna/dolna poprzeczka tego trybu — dlatego użytkownik nie widział różnicy.
    support_y = outer_y + direction * (panel_recess_depth + panel_rail_d / 2);
    // FIX251U: przy zaokrąglonych narożnikach ramka panelu nie może wchodzić
    // w strefę promienia narożnika. Używamy tylko prostego odcinka front/back.
    straight_limit_w = max(case_w - 2 * max(corner_r, 0) - 0.8, 1);
    support_w = min(panel_w, straight_limit_w);
    support_h = panel_h;
    support_bar = panel_rail_w;
    side_wall = max(panel_rail_d, 1.2);
    cheek_y = outer_y + direction * (panel_recess_depth / 2);
    cheek_depth = panel_recess_depth;
    relief = near_pcb ? center_relief_w : 0;

    for (sx = [-1, 1]) {{
        translate([panel_x + sx * (support_w / 2 - support_bar / 2), support_y, panel_z])
            cube([support_bar, panel_rail_d, support_h], center=true);
    }}

    split_center_bar(
        panel_x,
        support_y,
        panel_z - support_h / 2 + support_bar / 2,
        support_w,
        panel_rail_d,
        support_bar,
        relief
    );

    split_center_bar(
        panel_x,
        support_y,
        panel_z + support_h / 2 - support_bar / 2,
        support_w,
        panel_rail_d,
        support_bar,
        relief
    );

    for (sx = [-1, 1]) {{
        translate([
            panel_x + sx * (support_w / 2 + panel_clearance + side_wall / 2),
            cheek_y,
            panel_z
        ])
            cube([side_wall, cheek_depth, panel_h], center=true);
    }}

    bridge_w = panel_clearance + side_wall + 0.2;
    for (sx = [-1, 1]) {{
        translate([
            panel_x + sx * (support_w / 2 + bridge_w / 2 - 0.1),
            support_y,
            panel_z
        ])
            cube([bridge_w, panel_rail_d, panel_h], center=true);
    }}
}}

module panel_inside_retainers(panel_x, panel_w, panel_h, panel_z, wall_y, direction=1, near_pcb=false, center_relief_w=0) {{
    // FIX238ZX: dociski/podparcie od środka dla panelu wkładanego od wewnątrz.
    // Front/back pozostają gładkie od zewnątrz, a panel opiera się o wewnętrzną ramkę.
    retainer_y = wall_y + direction * (panel_th + 2 * panel_clearance + panel_rail_d / 2);
    side_h = max(panel_h, 1);
    rail = max(panel_rail_w, 0.4);
    straight_limit_w = max(case_w - 2 * max(corner_r, 0) - 0.8, 1);
    panel_w_eff = min(panel_w, straight_limit_w);
    relief = near_pcb ? center_relief_w : 0;

    for (sx = [-1, 1]) {{
        translate([panel_x + sx * (panel_w_eff / 2 - rail / 2), retainer_y, panel_z])
            cube([rail, panel_rail_d, side_h], center=true);
    }}

    // FIX251R: wolny środek rozcina także DOLNĄ i GÓRNĄ poprzeczkę ramki.
    // W FIX251P/Q pełna górna belka mogła zostać i nadal przeszkadzać PCB/złączom.
    split_center_bar(
        panel_x,
        retainer_y,
        panel_z - panel_h / 2 + rail / 2,
        panel_w_eff,
        panel_rail_d,
        rail,
        relief
    );

    split_center_bar(
        panel_x,
        retainer_y,
        panel_z + panel_h / 2 - rail / 2,
        panel_w_eff,
        panel_rail_d,
        rail,
        relief
    );
}}

module split_center_bar(center_x, center_y, center_z, total_w, depth_y, height_z, relief_w=0) {{
    // FIX251P: dla panelu blisko PCB można zostawić wolny środek ramki/szyny.
    // Zamiast pełnej poprzeczki przez środek tworzymy dwie krótkie belki boczne.
    safe_total_w = max(total_w, 0.1);
    safe_relief_w = min(max(relief_w, 0), max(safe_total_w - 0.2, 0));
    side_w = max((safe_total_w - safe_relief_w) / 2, 0);
    if (safe_relief_w <= 0.01 || side_w <= 0.05) {{
        translate([center_x, center_y, center_z])
            cube([safe_total_w, depth_y, height_z], center=true);
    }} else {{
        translate([center_x - safe_total_w / 2 + side_w / 2, center_y, center_z])
            cube([side_w, depth_y, height_z], center=true);
        translate([center_x + safe_total_w / 2 - side_w / 2, center_y, center_z])
            cube([side_w, depth_y, height_z], center=true);
    }}
}}

module panel_edge_pocket_block(panel_x, panel_w, panel_h, panel_z, wall_y, left_rail_w, right_rail_w, left_rail_d, right_rail_d, stop_x, stop_z_offset, stop_w, stop_h, stop_d, add_left_rail=true, add_right_rail=true, add_bottom_stop=true, direction=1, near_pcb=false, center_relief_w=0) {{
    pocket_clear = panel_pocket_clearance;
    // FIX251U: panel/szyny przy front/back z okrągłymi narożnikami muszą mieścić się
    // na prostym odcinku ściany, nie w promieniu narożnika.
    straight_limit_w = max(case_w - 2 * max(corner_r, 0) - 0.8, 1);
    panel_w_eff = min(panel_w, straight_limit_w);
    // FIX238O:
    // Z kieszeni steruje startem rzeczywistej kieszeni/szyn względem górnej powierzchni dna body.
    // Z=0 oznacza podparcie na podłodze. W SCAD dodajemy tylko techniczne wtopienie 0.2 mm,
    // żeby szyna i dolna belka były zespolone z dnem w slicerze.
    rail_floor_overlap = 0.2;
    pocket_bottom_z = bottom + max(panel_z, 0) - rail_floor_overlap;
    pocket_top_limit = max(bottom + 0.1, case_h - panel_lid_rim_clear_h);
    pocket_top_z = min(pocket_top_limit, pocket_bottom_z + max(panel_h, 0.1) + rail_floor_overlap);
    pocket_h = max(pocket_top_z - pocket_bottom_z, 0.1);
    pocket_z = pocket_bottom_z + pocket_h / 2;

    // FIX214B:
    // Parametry rail_w_side i rail_d_side są liczone wewnątrz pętli
    // dla danej strony. Nie ma już zmiennej rail_d poza zakresem.
    for (sx = [-1, 1]) {{
        side_enabled = (sx < 0 && add_left_rail) || (sx > 0 && add_right_rail);

        if (side_enabled) {{
            rail_w_side = (sx < 0) ? left_rail_w : right_rail_w;
            rail_d_side = (sx < 0) ? left_rail_d : right_rail_d;
            pocket_depth = panel_th + 2 * pocket_clear + rail_d_side;
            pocket_side_wall = max(rail_d_side, 1.2);
            pocket_slot_w = rail_w_side + 2 * pocket_clear;
            pocket_slot_x = panel_x + sx * (panel_w_eff / 2 - rail_w_side / 2);
            pocket_block_x = pocket_slot_x + sx * pocket_side_wall / 2;

            if (near_pcb) {{
                // FIX252A:
                // Panel blisko PCB: boczne prowadnice nie mogą wystawać głęboko
                // w stronę wnętrza obudowy. W tej konfiguracji traktujemy je
                // jako płaskie żebra wtopione w ramkę/ścianę, a nie jako pełne
                // głębokie kieszenie. Dzięki temu przy wkładaniu panelu od góry
                // słupko-szyny nie haczą o PCB ani złącza przy końcach płytki.
                flush_rail_d = max(rail_d_side, 0.8);
                translate([
                    pocket_slot_x,
                    wall_y + direction * flush_rail_d / 2,
                    pocket_z
                ])
                    cube([rail_w_side, flush_rail_d, pocket_h], center=true);
            }} else {{
                difference() {{
                    translate([
                        pocket_block_x,
                        wall_y + direction * pocket_depth / 2,
                        pocket_z
                    ])
                        cube([pocket_slot_w + pocket_side_wall, pocket_depth, pocket_h], center=true);

                    translate([
                        pocket_slot_x,
                        wall_y + direction * (panel_th / 2 + pocket_clear),
                        pocket_z + 0.1
                    ])
                        cube([pocket_slot_w, panel_th + 2 * pocket_clear, pocket_h + 0.4], center=true);
                }}
            }}
        }}
    }}

    rail_z = max(
        pocket_bottom_z + max(left_rail_w, right_rail_w) / 2,
        max(left_rail_w, right_rail_w) / 2
    );

    rail_d_max = max(left_rail_d, right_rail_d);
    rail_w_max = max(left_rail_w, right_rail_w);

    // FIX251Z:
    // W trybie panelu blisko PCB elementy poprzeczek/ograniczników nie mogą
    // wystawać w osi FRONT/BACK dalej niż sama ramka/szyna. Przycinamy je
    // do głębokości ramki i ustawiamy współliniowo z prowadnicą, żeby
    // „wtopiły się” w ramkę i nie utrudniały wsuwania panelu od góry.
    flush_depth = near_pcb ? rail_d_max : max(stop_d, 0.1);
    flush_y = wall_y + direction * (panel_th + 2 * pocket_clear + flush_depth / 2);

    if (add_bottom_stop) {{
        stop_w_safe = min(max(stop_w, 0.1), panel_w_eff);
        stop_h_safe = max(stop_h, 0.1);
        stop_d_safe = max(flush_depth, 0.1);
        stop_z = max(pocket_bottom_z + max(stop_z_offset, 0) + stop_h_safe / 2, stop_h_safe / 2);
        front_stop_y = near_pcb ? flush_y : wall_y + direction * (stop_d_safe / 2);
        split_center_bar(
            stop_x,
            front_stop_y,
            stop_z,
            stop_w_safe,
            stop_d_safe,
            stop_h_safe,
            near_pcb ? center_relief_w : 0
        );
    }}

    inner_stop_y = near_pcb ? flush_y : wall_y + direction * (
        panel_th + 2 * pocket_clear + rail_d_max / 2
    );
    relief = near_pcb ? center_relief_w : 0;
    split_center_bar(
        panel_x,
        inner_stop_y,
        rail_z,
        panel_w_eff,
        near_pcb ? flush_depth : rail_d_max,
        rail_w_max,
        relief
    );

    // FIX251R/FIX251Z: górna poprzeczka/prowadzenie kieszeni też ma wolny
    // środek i jest przycięta na równo z ramką w trybie blisko PCB.
    top_rail_z = pocket_top_z - rail_w_max / 2;
    if (pocket_h > rail_w_max * 1.8) {{
        split_center_bar(
            panel_x,
            inner_stop_y,
            top_rail_z,
            panel_w_eff,
            near_pcb ? flush_depth : rail_d_max,
            rail_w_max,
            relief
        );
    }}
}}

module panel_side_rails() {{
    if (front_panel_enabled && front_panel_slide_top) {{
        front_inner_y = -case_l / 2 + wall_front;
        // FIX239A: prowadnice/belka są elementem kieszeni w obudowie, nie częścią przesuwanego panelu.
        panel_edge_pocket_block(front_slide_pocket_x, front_slide_pocket_w, front_slide_pocket_h, front_slide_pocket_z, front_inner_y, front_slide_left_rail_w, front_slide_right_rail_w, front_slide_left_rail_d, front_slide_right_rail_d, front_slide_stop_x, front_slide_stop_z_offset, min(front_slide_stop_w, front_slide_pocket_w), front_slide_stop_h, front_slide_stop_d, front_slide_left_rail, front_slide_right_rail, front_slide_bottom_stop, 1, front_panel_near_pcb, front_panel_center_relief_w);
    }}

    if (back_panel_enabled && back_panel_slide_top) {{
        back_inner_y = case_l / 2 - wall_back;
        // FIX239A: prowadnice/belka są elementem kieszeni w obudowie, nie częścią przesuwanego panelu.
        panel_edge_pocket_block(back_slide_pocket_x, back_slide_pocket_w, back_slide_pocket_h, back_slide_pocket_z, back_inner_y, back_slide_left_rail_w, back_slide_right_rail_w, back_slide_left_rail_d, back_slide_right_rail_d, back_slide_stop_x, back_slide_stop_z_offset, min(back_slide_stop_w, back_slide_pocket_w), back_slide_stop_h, back_slide_stop_d, back_slide_left_rail, back_slide_right_rail, back_slide_bottom_stop, -1, back_panel_near_pcb, back_panel_center_relief_w);
    }}

    if (front_panel_enabled && front_panel_inside) {{
        front_inner_y = -case_l / 2 + wall_front;
        panel_inside_retainers(front_panel_x, front_panel_w, front_panel_h, front_panel_z, front_inner_y, 1, front_panel_near_pcb, front_panel_center_relief_w);
    }}

    if (back_panel_enabled && back_panel_inside) {{
        back_inner_y = case_l / 2 - wall_back;
        panel_inside_retainers(back_panel_x, back_panel_w, back_panel_h, back_panel_z, back_inner_y, -1, back_panel_near_pcb, back_panel_center_relief_w);
    }}

    // FIX252B:
    // Tryb „wpuszczany od przodu” nie powinien budować wewnętrznych szyn/słupko-szyn.
    // Wystarcza wgłębienie wycięte w ściance przez panel_recess_cuts().
    // Jeżeli panel ma być tylko osadzony od zewnątrz, dodatkowe prowadnice w środku
    // utrudniają montaż PCB i paneli, szczególnie przy płytce blisko front/back.
    // Szyny zostają tylko dla trybu „wsuwany od góry”, a wewnętrzne dociski tylko
    // dla trybu „wpuszczany od środka”.
}}
module panel_hole_cut(x_pos, z_pos, w, h, shape, radius=0, angle=0) {{
    // Otwór w osobnym panelu. Panel jest pionowy: X/Z, grubość w Y.
    translate([x_pos, 0, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height=panel_th + 0.6, center=true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module panel_recess_cut(x_pos, z_pos, w, h, shape, radius=0, depth=1, is_back=false, angle=0) {{
    // Wgłębienie w osobnym panelu bez przebicia na wylot.
    // Front panel: strona zewnętrzna -Y. Back panel: strona zewnętrzna +Y.
    d = min(max(depth, 0.01), max(panel_th - 0.05, 0.01));
    y_center = is_back ? panel_th / 2 - d / 2 + 0.01 : -panel_th / 2 + d / 2 - 0.01;
    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height=d + 0.04, center=true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module panel_recess_cut_preserve_opposite_skin(x_pos, z_pos, w, h, shape, radius=0, depth=1, is_back=false, angle=0) {{
    // W1746B3F: wariant dla stopniowanego switcha w osobnym panelu.
    // Naddatek CSG jest tylko po stronie, od której wykonywane jest wybranie;
    // przeciwległe lico pozostaje dokładnie w zadanej odległości.
    d = min(max(depth, 0.001), max(panel_th - 0.001, 0.001));
    guard = min(0.02, max(d / 4, 0.002));
    face = panel_th / 2;
    y_center = is_back
        ? face - (d - guard) / 2
        : -face + (d - guard) / 2;
    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height=d + guard, center=true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module panel_raised_feature(x_pos, z_pos, w, h, shape, radius=0, height=1, is_back=false, angle=0) {{
    // Wypukły element na osobnym panelu.
    d = max(height, 0.01);
    y_center = is_back ? panel_th / 2 + d / 2 : -panel_th / 2 - d / 2;
    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height=d, center=true)
                oriented_hole_shape_2d(shape, w, h, radius, angle);
}}

module panel_text_cut(txt, x_pos, z_pos, size=6, depth=1, rot=0, font_name="Liberation Sans", align="center", is_back=false, cut_through=true) {{
    // Tekst wycinany/grawerowany w osobnym panelu, w lokalnych współrzędnych panelu X/Z.
    // FIX127:
    // Panel back ma już dobrą stronę panelu po FIX126, ale wymaga odbicia X,
    // żeby napis nie był lustrzany na zewnętrznej stronie.
    d = cut_through ? panel_th + 0.6 : min(max(depth, 0.01), max(panel_th - 0.05, 0.01));
    translate([x_pos, 0, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height=d + 0.04, center=true)
                if (is_back)
                    mirror([1, 0, 0])
                        rotate([0, 0, rot])
                            text_shape_2d(txt, size, font_name, align);
                else
                    rotate([0, 0, rot])
                        text_shape_2d(txt, size, font_name, align);
}}

module panel_text_raised(txt, x_pos, z_pos, size=6, height=1, rot=0, font_name="Liberation Sans", align="center", is_back=false) {{
    // Tekst wypukły na osobnym panelu.
    // FIX126/FIX127:
    // Front ma napis na stronie -Y, back na stronie +Y.
    // Dla back dodatkowo odbijamy X, żeby napis nie był lustrzany.
    d = max(height, 0.45);
    y_center = is_back ? panel_th / 2 + d / 2 : -panel_th / 2 - d / 2;
    translate([x_pos, y_center, z_pos])
        rotate([90, 0, 0])
            linear_extrude(height=d, center=true)
                if (is_back)
                    mirror([1, 0, 0])
                        rotate([0, 0, rot])
                            text_shape_2d(txt, size, font_name, align);
                else
                    rotate([0, 0, rot])
                        text_shape_2d(txt, size, font_name, align);
}}

module panel_plate(panel_w, panel_h, panel_z, is_back=false) {{
    // Panel jako osobna pionowa płytka w płaszczyźnie X/Z.
    // Grubość idzie w osi Y.
    union() {{
        difference() {{
            rotate([90, 0, 0])
                linear_extrude(height=panel_th, center=true)
                    case_rect_2d(panel_w, panel_h, panel_corner_r);

            if (!is_back) {{
                {params["front_panel_holes_scad"]}
            }}

            if (is_back) {{
                {params["back_panel_holes_scad"]}
            }}

            if (!is_back) {{
                {params["front_panel_text_cut_scad"]}
            }}

            if (is_back) {{
                {params["back_panel_text_cut_scad"]}
            }}
        }}

        if (!is_back) {{
            {params["front_panel_raised_scad"]}
        }}

        if (is_back) {{
            {params["back_panel_raised_scad"]}
        }}

        if (!is_back) {{
            {params["front_panel_text_raised_scad"]}
        }}

        if (is_back) {{
            {params["back_panel_text_raised_scad"]}
        }}

        // FIX255A: wypustki wciskane z tyłu panelu.
        panel_press_tabs(panel_w, panel_h, panel_z, is_back);
    }}
}}

module panel_front() {{
    translate([0, 0, 0])
        panel_plate(front_panel_w, front_panel_h, front_panel_z, false);
}}

module panel_back() {{
    translate([0, 0, 0])
        panel_plate(back_panel_w, back_panel_h, back_panel_z, true);
}}

module body() {{
    difference() {{
        union() {{
            difference() {{
                body_shell_without_holes();

        // Otwory w ścianach dolnej części.
                {params["body_holes_scad"]}

        // Teksty wycinane/wklęsłe w ścianach dolnej części.
                {params["body_text_cut_scad"]}

        // Automatyczne gniazda i techniczne wycięcia pod panele front/back.
                panel_recess_cuts();
                // W1746A: płytki odcisk „udawanego” panelu scalonego ze ścianą.
                integrated_panel_wall_cuts();
                panel_back_clearance_cuts();

        // Brak wycinanych kanałów bocznych; moduł pusty w FIX67.
                panel_hidden_side_channel_cuts();

        // Wcięcia / gniazda pod zatrzaski pokrywki.
                body_snap_receiver_cuts();

        // FIX259A/FIX259D: dolny otwór serwisowy pod klapkę LiPo.
                battery_lipo_hatch_cut();

        // FIX259F: realne otwory śrub klapki w body.
                battery_lipo_hatch_screw_cuts();
            }}

    // FIX269Y: opcjonalna membrana technologiczna nad otworem klapki LiPo.
            battery_lipo_print_membrane();

    // Wypukłe elementy na ścianach dolnej części.
            {params["body_raised_scad"]}

    // Wypukłe teksty na ścianach dolnej części.
            {params["body_text_raised_scad"]}

    // Wewnętrzne przegrody / organizer.
            internal_dividers();

    // FIX258A: niska ramka/uchwyt płaskiego LiPo na dnie body.
            battery_lipo_retention_tray();

    // FIX259B/FIX259E: alternatywna wnęka/kieszeń LiPo z otworami na przewody i sufitem.
            battery_lipo_pocket_holder();

    // FIX259F: niskie gniazda/wzmocnienia śrub dla klapki baterii.
            battery_lipo_hatch_screw_receivers();

    // Wewnętrzne tylne prowadnice i dolny ogranicznik panelu.
            panel_side_rails();

    // Słupki dodajemy po wykonaniu otworów i gniazd.
            body_posts_under_pcb();

    // Regulowany uchwyt krawędziowy PCB bez śrub.
            pcb_edge_holder();
        }}

        // FIX271ZY: przelotowe otwory bottom/bottom_inside wycinaja tez dodatki BODY.
        {params["body_final_cuts_scad"]}

        // W1746A6: ponowne wybicie otworów panelu scalonego po WSZYSTKICH
        // dodatkach BODY usuwa resztki widoczne jako kropka w oknie FRONT/BACK.
        integrated_panel_final_through_cuts();
    }}
}}


"""

def _render_rectangular_lid_scad(params):
    """Renderuje blok SCAD pokrywy LID."""
    return f"""// ============================================================================
// POKRYWA
// ============================================================================

module lid_plate_without_holes() {{
    // Dla outer_skirt płyta pokrywki musi mieć taki sam zewnętrzny obrys jak rant.
    plate_w = lid_style == "outer_skirt" ? outer_skirt_outer_w : lid_outer_w;
    plate_l = lid_style == "outer_skirt" ? outer_skirt_outer_l : lid_outer_l;
    plate_r = lid_style == "outer_skirt"
        ? max(corner_r + lid_rim_wall, 0.1)
        : max(corner_r - lid_gap, 0.1);

    // Uproszczona faza/zaokrąglenie górnej krawędzi:
    // dolna część ma pełny obrys, cienka górna część jest minimalnie zmniejszona.
    // To nie jest idealny fillet 3D, ale daje bezpieczną fazę do druku FDM.
    if (lid_top_edge > 0) {{
        union() {{
            case_box(
                plate_w,
                plate_l,
                max(lid_th - lid_top_edge, 0.1),
                plate_r
            );

            translate([0, 0, max(lid_th - lid_top_edge, 0.1)])
                case_box(
                    max(plate_w - 2 * lid_top_edge, 0.1),
                    max(plate_l - 2 * lid_top_edge, 0.1),
                    lid_top_edge,
                    max(plate_r - lid_top_edge, 0.1)
                );
        }}
    }} else {{
        case_box(
            plate_w,
            plate_l,
            lid_th,
            plate_r
        );
    }}
}}

module lid_rim() {{
    // inner_rim: rant wchodzi do wnętrza obudowy.
    if (lid_style == "inner_rim" && rim_outer_w > 0 && rim_outer_l > 0 && rim_inner_w > 0 && rim_inner_l > 0) {{
        translate([inner_x, inner_y, -lid_rim_h])
            difference() {{
                case_box(
                    rim_outer_w,
                    rim_outer_l,
                    lid_rim_h,
                    max(corner_r - max_wall - lid_gap, 0.1)
                );

                translate([0, 0, -0.1])
                    case_box(
                        rim_inner_w,
                        rim_inner_l,
                        lid_rim_h + 0.2,
                        max(corner_r - max_wall - lid_gap - lid_rim_wall, 0.1)
                    );
            }}
    }}

    // outer_skirt: rant zewnętrzny, pokrywka nakładana na obudowę od zewnątrz.
    // Wewnętrzny wymiar jest większy od obudowy o lid_gap, żeby była tolerancja.
    if (lid_style == "outer_skirt" && outer_skirt_outer_w > 0 && outer_skirt_outer_l > 0 && outer_skirt_inner_w > 0 && outer_skirt_inner_l > 0) {{
        translate([0, 0, -lid_rim_h])
            difference() {{
                case_box(
                    outer_skirt_outer_w,
                    outer_skirt_outer_l,
                    lid_rim_h,
                    max(corner_r + lid_rim_wall, 0.1)
                );

                translate([0, 0, -0.1])
                    case_box(
                        outer_skirt_inner_w,
                        outer_skirt_inner_l,
                        lid_rim_h + 0.2,
                        max(corner_r + lid_gap, 0.1)
                    );
            }}
    }}
}}

module lid_back_panel_inward_clearance_cut() {{
    // Z81: luz dla PANEL_BACK ma być wyłącznie WEWNĄTRZ obudowy.
    // Poprzednia wersja kończyła cut_y1 na case_l/2+0.30, czyli przecinała
    // całą ścianę BACK aż poza zewnętrzne lico. W dokładnym 3D dawało to
    // poziomą szczelinę nad pseudo-panelem, mimo że rzut 2D był poprawny.
    if (back_panel_enabled) {{
        inward_clear = 2.50;
        side_fit_clear = 0.25;
        cut_w = max(back_panel_w + 2*side_fit_clear, 4.0);

        back_inner_y = case_l/2 - wall_back;
        cut_y0 = back_inner_y - inward_clear;
        // Tylko minimalnie wchodzimy w wewnętrzne lico, aby subtraction był
        // stabilny numerycznie. Zewnętrzna skóra BACK pozostaje pełna.
        inner_face_fuse = min(max(0.06, 0.02), max(wall_back - 0.30, 0.02));
        cut_y1 = back_inner_y + inner_face_fuse;
        cut_d = max(cut_y1-cut_y0,0.80);

        // Dolną krawędź luzu wiążemy z PRAWDZIWĄ górą pseudo-panelu,
        // a nie z lid_rim_h. Dzięki temu działa dla innych wysokości panelu.
        panel_top_z = back_panel_z + back_panel_h/2;
        lid_plane_global = case_h - shell_upper_top_th;
        panel_top_clear = 0.50;
        cut_z0_local = panel_top_z - panel_top_clear - lid_plane_global;
        cut_z1_local = 0.30;
        cut_h = max(cut_z1_local - cut_z0_local, 0.80);

        translate([back_panel_x-cut_w/2,cut_y0,cut_z0_local])
            cube([cut_w,cut_d,cut_h],center=false);
    }}
}}

module lid_back_panel_side_seal_solid(split_z, lid_plane_z) {{
    // A50H15Z10: finalne uszczelnienie dwóch bocznych końców strefy BACK.
    // Odtwarzamy prawdziwą skorupę wyłącznie POZA szerokością pseudo-panelu.
    // Dzięki temu żadne wcześniejsze wycięcie nie może zostawić przebicia
    // LEFT/RIGHT, a centralny luz panelu pozostaje nietknięty.
    if (back_panel_enabled && back_panel_integrated) {{
        seal_overlap_x = 0.08;
        // Z11: uszczelnienie musi przejść przez PEŁNĄ grubość dachu.
        // Z10 kończyło się 0.30 mm nad jego spodem i pozostawiało otwór
        // widoczny od góry. Nie schodzimy też poniżej płaszczyzny druku.
        seal_z0 = split_z;
        seal_z1 = case_h + 0.10;
        seal_h = max(seal_z1-seal_z0,0.20);
        seal_z = (seal_z0+seal_z1)/2;
        difference() {{
            intersection() {{
                difference() {{
                    case_box(case_w, case_l, case_h, corner_r);
                    translate([inner_x,inner_y,-0.10])
                        case_box(inner_w,inner_l,case_h+0.20,max(corner_r-max_wall,0.1));
                }}
                union() {{
                    // A50H15Z17: uszczelnienie zaczyna się dopiero za nowym
                    // luzem 0.25 mm na stronę, aby nie zamknąć go ponownie.
                    side_fit_clear = 0.25;
                    left_edge = back_panel_x-back_panel_w/2-side_fit_clear+seal_overlap_x;
                    right_edge = back_panel_x+back_panel_w/2+side_fit_clear-seal_overlap_x;
                    translate([-case_w/2-0.20,case_l/2-wall_back-0.10,seal_z0])
                        cube([left_edge+case_w/2+0.20,wall_back+0.20,seal_h],center=false);
                    translate([right_edge,case_l/2-wall_back-0.10,seal_z0])
                        cube([case_w/2-right_edge+0.20,wall_back+0.20,seal_h],center=false);
                }}
            }}
            {params["body_holes_scad"]}
            {params["body_text_cut_scad"]}
        }}
    }}
}}

module lid_post_at_position(x, y) {{
    translate([x, y, -lid_post_h])
        screw_post_param(lid_post_d, lid_post_h, lid_post_hole_d);
}}

module lid_posts_under() {{
    if (lid_posts) {{
        if (post_enabled_fl) lid_post_at_position(lid_post_fl_x, lid_post_fl_y);
        if (post_enabled_fr) lid_post_at_position(lid_post_fr_x, lid_post_fr_y);
        if (post_enabled_bl) lid_post_at_position(lid_post_bl_x, lid_post_bl_y);
        if (post_enabled_br) lid_post_at_position(lid_post_br_x, lid_post_br_y);
    }}
}}

module lid_snap_tabs() {{
    // Proste zatrzaski testowe na czterech bokach pokrywki.
    // Wymagają później praktycznego testu i ewentualnej korekty pod materiał.
    if (lid_snaps) {{
        // przód / tył
        translate([0, -lid_outer_l / 2 + lid_snap_d / 2, -lid_snap_h])
            cube([lid_snap_w, lid_snap_d, lid_snap_h], center=true);
        translate([0, lid_outer_l / 2 - lid_snap_d / 2, -lid_snap_h])
            cube([lid_snap_w, lid_snap_d, lid_snap_h], center=true);

        // lewa / prawa
        translate([-lid_outer_w / 2 + lid_snap_d / 2, 0, -lid_snap_h])
            cube([lid_snap_d, lid_snap_w, lid_snap_h], center=true);
        translate([lid_outer_w / 2 - lid_snap_d / 2, 0, -lid_snap_h])
            cube([lid_snap_d, lid_snap_w, lid_snap_h], center=true);
    }}
}}


module lid_panel_slide_locks() {{
    // Wypustki/blokady od spodu pokrywki dla paneli wsuwanych od gory.
    // FIX76: generowane TYLKO gdy zaznaczona jest opcja:
    // "Wypustki/blokada panelu wsuwanego od spodu pokrywki".
    // Nie jest to to samo co zatrzaski boczne pokrywki.
    if (panel_slide_lid_lock == true) {{
        if (front_panel_enabled && front_panel_slide_top) {{
            lock_y = -case_l / 2 + wall_front + panel_th / 2 + panel_pocket_clearance;
            translate([front_slide_pocket_x, lock_y, -panel_slide_lock_h / 2])
                cube([
                    min(panel_slide_lock_w, max(front_slide_pocket_w - (front_slide_left_rail ? front_slide_left_rail_w : 0) - (front_slide_right_rail ? front_slide_right_rail_w : 0), 1)),
                    panel_slide_lock_d,
                    panel_slide_lock_h
                ], center=true);
        }}

        if (back_panel_enabled && back_panel_slide_top) {{
            lock_y = case_l / 2 - wall_back - panel_th / 2 - panel_pocket_clearance;
            translate([back_slide_pocket_x, lock_y, -panel_slide_lock_h / 2])
                cube([
                    min(panel_slide_lock_w, max(back_slide_pocket_w - (back_slide_left_rail ? back_slide_left_rail_w : 0) - (back_slide_right_rail ? back_slide_right_rail_w : 0), 1)),
                    panel_slide_lock_d,
                    panel_slide_lock_h
                ], center=true);
        }}
    }}
}}
module lid_display_mount_under() {{
    // FIX86:
    // Uniwersalne mocowanie wyświetlacza od spodu pokrywki.
    // Od góry wycinane jest okno, a od spodu dodawana jest ramka/kieszeń i 4 słupki.
    if (lid_display_enabled && !tilting_tft_lid_enabled) {{
        frame_w = max(lid_display_pocket_w + 2 * lid_display_frame_wall, 0.1);
        frame_h = max(lid_display_pocket_h + 2 * lid_display_frame_wall, 0.1);
        frame_depth = max(lid_display_pocket_depth, 0.1);

        translate([lid_display_frame_x, lid_display_frame_y, -frame_depth])
            difference() {{
                cube([frame_w, frame_h, frame_depth], center=false);
                translate([lid_display_frame_wall, lid_display_frame_wall, -0.1])
                    cube([max(lid_display_pocket_w, 0.1), max(lid_display_pocket_h, 0.1), frame_depth + 0.2], center=false);
            }}

        // Korekta centrowania ramki względem punktu X/Y.
        // Powyższy difference jest lokalnie od narożnika, więc przesuwamy cały układ przez wrapper.
    }}
}}

module lid_display_mount_centered() {{
    if (lid_display_enabled && !tilting_tft_lid_enabled) {{
        // FIX101:
        // Mocowanie wyświetlacza musi realnie przecinać się z pokrywką.
        // Wcześniej ramka/słupki dochodziły tylko do płaszczyzny Z=0,
        // co w OpenSCAD mogło wyglądać jak element wiszący "w powietrzu".
        bridge_overlap = min(max(lid_th * 0.25, 0.25), 0.8);

        frame_w = max(
            max(lid_display_pocket_w, lid_display_window_w + 2 * lid_display_frame_wall) + 2 * lid_display_frame_wall,
            0.1
        );
        frame_h = max(
            max(lid_display_pocket_h, lid_display_window_h + 2 * lid_display_frame_wall) + 2 * lid_display_frame_wall,
            0.1
        );
        pocket_cut_w = max(lid_display_pocket_w, lid_display_window_w + 2 * clearance);
        pocket_cut_h = max(lid_display_pocket_h, lid_display_window_h + 2 * clearance);
        frame_depth = max(lid_display_pocket_depth, 0.1);

        translate([lid_display_frame_x - frame_w / 2, lid_display_frame_y - frame_h / 2, -frame_depth])
            difference() {{
                // Wysokość większa o bridge_overlap, żeby ramka weszła w pokrywkę.
                cube([frame_w, frame_h, frame_depth + bridge_overlap], center=false);
                translate([
                    (frame_w - pocket_cut_w) / 2,
                    (frame_h - pocket_cut_h) / 2,
                    -0.1
                ])
                    cube([pocket_cut_w, pocket_cut_h, frame_depth + bridge_overlap + 0.2], center=false);
            }}

        // 4 słupki montażowe pod płytkę wyświetlacza albo pod ramkę dociskową.
        if (lid_display_posts_enabled) {{
            for (sx = [-1, 1]) {{
                for (sy = [-1, 1]) {{
                    translate([
                        lid_display_posts_x + sx * lid_display_screw_spacing_x / 2,
                        lid_display_posts_y + sy * lid_display_screw_spacing_y / 2,
                        -lid_display_post_h
                    ])
                        difference() {{
                            // Słupek też wchodzi minimalnie w pokrywkę.
                            cylinder(d = lid_display_post_d, h = lid_display_post_h + bridge_overlap);
                            translate([0, 0, -0.1])
                                cylinder(d = lid_display_screw_d + clearance, h = lid_display_post_h + bridge_overlap + 0.2);
                        }}
                }}
            }}
        }}
    }}
}}

module lid_display_window_cut() {{
    if (lid_display_enabled && !tilting_tft_lid_enabled) {{
        translate([lid_display_x, lid_display_y, -0.2])
            linear_extrude(height = lid_th + lid_display_pocket_depth + lid_display_post_h + 0.6)
                rounded_rect_2d(
                    max(lid_display_window_w, 0.1),
                    max(lid_display_window_h, 0.1),
                    min(1.2, min(lid_display_window_w, lid_display_window_h) / 5)
                );
    }}
}}

module lid_display_clamp() {{
    // FIX87:
    // Osobna dolna osłona / ramka dociskowa wyświetlacza.
    // Drukowana jako oddzielny element albo pokazywana w assembly obok pokrywki.
    if (lid_display_enabled && lid_display_clamp_enabled) {{
        difference() {{
            linear_extrude(height = max(lid_display_clamp_th, 0.1))
                rounded_rect_2d(
                    max(lid_display_clamp_w, 0.1),
                    max(lid_display_clamp_h, 0.1),
                    min(lid_display_clamp_corner_r, min(lid_display_clamp_w, lid_display_clamp_h) / 2 - 0.01)
                );

            // Tryb ramki: środek wycięty, zostaje docisk krawędzi.
            if (!lid_display_clamp_full) {{
                translate([0, 0, -0.1])
                    linear_extrude(height = lid_display_clamp_th + 0.2)
                        rounded_rect_2d(
                            max(lid_display_clamp_window_w, 0.1),
                            max(lid_display_clamp_window_h, 0.1),
                            min(lid_display_clamp_corner_r, min(lid_display_clamp_window_w, lid_display_clamp_window_h) / 2 - 0.01)
                        );
            }}

            // Otwory pod śruby mocujące osłonę do słupków w pokrywce.
            for (sx = [-1, 1]) {{
                for (sy = [-1, 1]) {{
                    translate([
                        sx * lid_display_screw_spacing_x / 2,
                        sy * lid_display_screw_spacing_y / 2,
                        -0.1
                    ])
                        cylinder(d = lid_display_clamp_hole_d + clearance, h = lid_display_clamp_th + 0.2);
                }}
            }}
        }}
    }}
}}

module lid_display_bezel() {{
    // FIX278M: osobna ramka wciskana w otwór wyświetlacza.
    // Tuleja osadcza jest drukowana od Z=0, kołnierz ozdobny znajduje się nad nią.
    if (lid_display_enabled && lid_display_bezel_enabled) {{
        outer_w = max(lid_display_bezel_outer_w, 0.2);
        outer_h = max(lid_display_bezel_outer_h, 0.2);
        base_th = max(lid_display_bezel_th, 0.2);
        insert_d = max(lid_display_bezel_insert_depth, 0.2);
        wall = max(lid_display_bezel_insert_wall, 0.35);
        fit = max(lid_display_bezel_fit_clearance, 0);
        sleeve_outer_w = max(lid_display_window_w - 2*fit, 0.4);
        sleeve_outer_h = max(lid_display_window_h - 2*fit, 0.4);
        sleeve_inner_w = max(sleeve_outer_w - 2*wall, 0.2);
        sleeve_inner_h = max(sleeve_outer_h - 2*wall, 0.2);
        inner_w = min(max(lid_display_bezel_window_w, 0.1), outer_w - 0.2);
        inner_h = min(max(lid_display_bezel_window_h, 0.1), outer_h - 0.2);
        cr = min(max(lid_display_bezel_corner_r, 0), min(outer_w, outer_h) / 2 - 0.01);
        sleeve_cr = min(cr, min(sleeve_outer_w, sleeve_outer_h)/2 - 0.01);
        difference() {{
            union() {{
                // Dolna tuleja wchodząca w otwór LID.
                linear_extrude(height=insert_d)
                    difference() {{
                        rounded_rect_2d(sleeve_outer_w, sleeve_outer_h, sleeve_cr);
                        rounded_rect_2d(sleeve_inner_w, sleeve_inner_h, max(sleeve_cr-wall,0));
                    }}
                // Widoczny kołnierz na zewnętrznej stronie LID.
                translate([0,0,insert_d])
                    linear_extrude(height=base_th)
                        rounded_rect_2d(outer_w, outer_h, cr);
                if (lid_display_bezel_rim_enabled && lid_display_bezel_rim_h > 0 && lid_display_bezel_rim_w > 0) {{
                    translate([0,0,insert_d+base_th])
                        linear_extrude(height=max(lid_display_bezel_rim_h,0.1))
                            difference() {{
                                rounded_rect_2d(outer_w, outer_h, cr);
                                rounded_rect_2d(
                                    max(outer_w - 2*lid_display_bezel_rim_w, 0.1),
                                    max(outer_h - 2*lid_display_bezel_rim_w, 0.1),
                                    max(cr - lid_display_bezel_rim_w, 0)
                                );
                            }}
                }}
                // W1746B3Z1A5: wypustki blokujące mają niezależną regulację
                // położenia wzdłuż tulei. Parametr *_inside_shift = 0 zachowuje
                // dotychczasowe położenie; dodatnia wartość przesuwa wypustki
                // w stronę końca tulei po stronie INSIDE. Ograniczenie chroni
                // przed wyjściem wypustki poza długość tulei.
                if (lid_display_bezel_lock_enabled && lid_display_bezel_lock_size > 0 && lid_display_bezel_lock_h > 0) {{
                    lock_h_eff = min(lid_display_bezel_lock_h, insert_d);
                    lock_shift_max = max(insert_d - 1.5*lock_h_eff, 0);
                    lock_shift = min(max(lid_display_bezel_lock_inside_shift, 0), lock_shift_max);
                    lock_z = max(lock_h_eff/2, insert_d-lid_display_bezel_lock_h-lock_shift);
                    for (sx=[-1,1])
                        translate([sx*(sleeve_outer_w/2 + lid_display_bezel_lock_size/2),0,lock_z])
                            cube([lid_display_bezel_lock_size, max(sleeve_outer_h*0.28,1.0), lock_h_eff], center=true);
                    for (sy=[-1,1])
                        translate([0,sy*(sleeve_outer_h/2 + lid_display_bezel_lock_size/2),lock_z])
                            cube([max(sleeve_outer_w*0.28,1.0), lid_display_bezel_lock_size, lock_h_eff], center=true);
                }}
            }}
            translate([0,0,-0.1])
                linear_extrude(height=insert_d + base_th + max(lid_display_bezel_rim_h,0) + 0.2)
                    rounded_rect_2d(
                        min(inner_w,sleeve_inner_w),
                        min(inner_h,sleeve_inner_h),
                        min(cr, min(inner_w, inner_h)/2 - 0.01)
                    );
        }}
    }}
}}

module lid_display_bezel_fit_test() {{
    // FIX278T: mały narożnik rzeczywistej ramki do szybkiego testu pasowania.
    // Fragment zachowuje prawdziwy luz, grubość tulei, rancik i wypustki.
    if (lid_display_enabled && lid_display_bezel_enabled) {{
        test_w = min(max(14, lid_display_bezel_insert_depth*3 + 7), max(lid_display_bezel_outer_w/2, 14));
        test_h = min(max(14, lid_display_bezel_insert_depth*3 + 7), max(lid_display_bezel_outer_h/2, 14));
        total_z = lid_display_bezel_insert_depth + lid_display_bezel_th +
                  (lid_display_bezel_rim_enabled ? max(lid_display_bezel_rim_h,0) : 0) + 1;
        intersection() {{
            lid_display_bezel();
            translate([
                lid_display_bezel_outer_w/2 - test_w/2,
                lid_display_bezel_outer_h/2 - test_h/2,
                total_z/2 - 0.5
            ]) cube([test_w, test_h, total_z], center=true);
        }}
    }}
}}

module lid_display_bezel_fit_segment() {{
    // FIX278U: regulowany prosty odcinek rzeczywistej ramki do pełnego testu profilu.
    // Zachowuje tuleję, kołnierz, rancik oraz boczną wypustkę blokującą.
    if (lid_display_enabled && lid_display_bezel_enabled) {{
        seg_len = min(max(lid_display_bezel_fit_test_length, 12), max(lid_display_bezel_outer_w, 12));
        seg_depth = min(max(12, lid_display_bezel_insert_depth*3 + 6), max(lid_display_bezel_outer_h/2, 12));
        total_z = lid_display_bezel_insert_depth + lid_display_bezel_th +
                  (lid_display_bezel_rim_enabled ? max(lid_display_bezel_rim_h,0) : 0) + 1;
        intersection() {{
            lid_display_bezel();
            translate([0, lid_display_bezel_outer_h/2 - seg_depth/2, total_z/2 - 0.5])
                cube([seg_len, seg_depth, total_z], center=true);
        }}
    }}
}}

module lid_display_bezel_in_lid_position() {{
    if (lid_display_enabled && lid_display_bezel_enabled) {{
        // Kołnierz zaczyna się dokładnie na zewnętrznej powierzchni LID,
        // a tuleja schodzi w otwór.
        translate([lid_display_bezel_x, lid_display_bezel_y, lid_th-lid_display_bezel_insert_depth])
            lid_display_bezel();
    }}
}}

module lid_display_clamp_in_lid_position() {{
    if (lid_display_enabled && lid_display_clamp_enabled) {{
        translate([
            lid_display_frame_x,
            lid_display_frame_y,
            -lid_display_post_h - lid_display_clamp_offset_z - lid_display_clamp_th
        ])
            lid_display_clamp();
    }}
}}

module lid_solid_without_holes() {{
    union() {{
        lid_plate_without_holes();
        lid_rim();
        lid_posts_under();
        lid_snap_tabs();
        lid_panel_slide_locks();
        lid_display_mount_centered();
        // A50H8: ukryty zawias dodajemy dopiero po wycięciu gniazda klapki,
        // aby otwór LID nie podcinał tulei zawiasu.

        // Wypukłe elementy na pokrywce.
        {params["lid_raised_scad"]}

        // Wypukłe teksty na pokrywce.
        {params["lid_text_raised_scad"]}
    }}
}}

module lid_mount_cut_at(x, y) {{
    translate([x, y, -max(lid_rim_h, body_post_h) - 0.1])
        cylinder(d = body_post_hole_d + clearance, h = lid_th + max(lid_rim_h, body_post_h) + 0.2);
    translate([x, y, lid_th - 1.2])
        cylinder(d = screw_head_d + clearance, h = 1.4);
}}

module lid() {{
    union() {{
    difference() {{
        lid_solid_without_holes();

        if (lid_mount_holes) {{
            // FIX271R: każdy otwór pokrywki ma niezależne X/Y.
            if (post_enabled_fl) lid_mount_cut_at(lid_hole_fl_x, lid_hole_fl_y);
            if (post_enabled_fr) lid_mount_cut_at(lid_hole_fr_x, lid_hole_fr_y);
            if (post_enabled_bl) lid_mount_cut_at(lid_hole_bl_x, lid_hole_bl_y);
            if (post_enabled_br) lid_mount_cut_at(lid_hole_br_x, lid_hole_br_y);
        }}

        // Klasyczne okno TFT działa tylko dla LID_MODE=CLASSIC.
        lid_display_window_cut();
        // A50H8: przy ruchomym TFT fragment dachu jest zastępowany klapką.
        tilting_tft_lid_flap_opening_cut(lid_th);
        // A50H15S: małe wycięcie palca po stronie przeciwnej do zawiasu.
        tilting_tft_lid_lift_notch_cut(lid_th);
        // A50H9/A50B: w trybie osobnej bazy LID dostaje dwa otwory mocujące bazę.
        tilting_tft_separate_base_mount_cuts(lid_th);
        // Otwór osi oraz przepust kabla są wycinane tylko dla zawiasu zintegrowanego.
        tilting_tft_lid_hinge_bore_cut(lid_th);
        // A50H13: dla H8 fizyczny kanał serwisowy prowadzi pin od lewej/prawej
        // zewnętrznej ścianki LID do wspólnej osi zawiasu.
        tilting_tft_lid_pin_access_cut(lid_th);
        tilting_tft_lid_cable_cut(lid_th);
        // A50H15S: lokalny luz przy PANEL_BACK, 2 mm W GŁĄB obudowy.
        lid_back_panel_inward_clearance_cut();
        // Z64: przed dodaniem pełnej kieszeni wytnij światło wnęki USB-C.
        lid_inside_usb_pocket_cut(lid_th);

        // Dodatkowe otwory w pokrywie.
        {params["lid_holes_scad"]}

        // Teksty wycinane/wklęsłe w pokrywie.
        {params["lid_text_cut_scad"]}
    }}

    // Z87: późniejsze dodatki TFT/LID grupujemy w JEDEN pakiet CSG.
    // Z86 odejmował ten sam długi kanał bolca w kilku osobnych difference(),
    // co w OpenSCAD 2021.01 powodowało eksplozję normalizacji >400k elementów.
    // Geometria pozostaje ta sama, ale pin_access_cut jest wykonywany tylko raz.
    difference() {{
        union() {{
            tilting_tft_lid_closed_stops_solid(lid_th);

            // Z64: światło USB-C przecina kieszeń 0° przed wspólnym post-passem.
            difference() {{
                tilting_tft_lid_zero_pocket_solid(lid_th);
                lid_inside_usb_pocket_cut(lid_th);
            }}

            lid_inside_usb_pocket_solid(lid_th);

            // Zawias jest elementem LID, ale powstaje PO wycięciu otworu klapki.
            difference() {{
                tilting_tft_lid_hinge_solid(lid_th);
                tilting_tft_lid_hinge_bore_cut(lid_th);
                // A50H15Z1: stały zawias LID pozostaje pełny; luz 0° wykonujemy w ruchomej klapce.
                tilting_tft_lid_angle_detent_pocket_cut(lid_th);
                tilting_tft_lid_cable_cut(lid_th);
                lid_back_panel_inward_clearance_cut();
            }}
        }}
        // Jeden ciągły przelot od zewnętrznej ścianki przez cały pakiet dodatków.
        tilting_tft_lid_pin_access_cut(lid_th);
    }}
    }}
}}


"""

def _render_rectangular_halves_scad(params, lightpipe_modules_scad, tilting_display_modules_scad):
    """Renderuje połączenia, dwie połówki i moduły części pomocniczych."""
    return f"""// ============================================================================
// FIX266 — OBUDOWA DZIELONA POZIOMO NA DWIE POŁÓWKI
// ============================================================================

module half_clip(z0, z1) {{
    translate([-case_w, -case_l, z0])
        cube([2 * case_w, 2 * case_l, max(z1 - z0, 0.01)], center=false);
}}

// FIX270S: pióro i rowek muszą po pełnym renderze CGAL pozostawić
// rzeczywistą zewnętrzną ściankę. W starszej wersji rowek miał szerokość
// shell_joint_th + clearance. Gdy LEFT/RIGHT miały dokładnie 1.5 mm,
// rowek 1.5 mm usuwał całą dolną krawędź ściany i znikał w STL.
function half_joint_min_wall() = min(wall_front, wall_back, wall_left, wall_right);
// W1746B3P: shell_joint_clearance jest zgodnie z opisem w UI ŁĄCZNYM luzem
// pióro–rowek w osi X/Y. Generator historycznie dodawał całą wartość po
// każdej stronie pióra, więc np. 0.30 mm dawało 0.60 mm różnicy wymiaru i
// pozwalało LID pływać około +/-0.30 mm. Teraz na jedną stronę przypada połowa.
function half_joint_side_clearance() = max(shell_joint_clearance / 2, 0);
function half_joint_outer_skin() = min(
    max(audit_tight_case ? 0.65 : 0.80, half_joint_side_clearance() + 0.10),
    max(half_joint_min_wall() - 0.35, 0.35)
);
function half_joint_groove_th() = max(min(shell_joint_th + half_joint_side_clearance(), half_joint_min_wall() - half_joint_outer_skin()), 0.35);
function half_joint_tongue_th() = max(min(shell_joint_th, half_joint_groove_th() - half_joint_side_clearance()), 0.30);

// FIX278W121 MEGA: techniczne epsilon CGAL dla połączenia dwóch połówek.
// Nie zmienia nominalnych wymiarów montażowych. Usuwa styki dokładnie
// powierzchnia-do-powierzchni, które po triangulacji STL tworzyły lokalne
// krawędzie wielokrotne na linii podziału i przy kulistych zatrzaskach.
half_cgal_fuse_eps = 0.05;
half_snap_plane_eps = 0.06;
// FIX278W121: dodatnie zachodzenie kieszeni na kanał rowka.
// Płaska granica przyciętej kuli nie może kończyć się dokładnie na
// granicy rowka, bo CGAL tworzy wtedy krawędź wielokrotną.
half_snap_socket_overlap_eps = 0.12;
// FIX278W1745O3: rowek górnej połówki jest bryłą odejmującą. Jego wewnętrzna
// granica nie może być dokładnie współpłaszczyznowa z już wydrążoną wnęką,
// bo OpenSCAD 2021.01 zwraca wtedy Nef "Simple: no" mimo poprawnego wyglądu.
// Cutter nachodzi więc 0.12 mm WYŁĄCZNIE na obszar, który i tak jest pusty.
// Nominalny wymiar pióra, szerokość rowka od strony ściany i luz montażowy
// pozostają bez zmian.
half_joint_cavity_overlap_eps = 0.12;

// Pierścień jest oparty o wewnętrzny obrys ścian. extra>0 oznacza rowek,
// extra=0 oznacza pióro. Obie części korzystają z tej samej bezpiecznej pary.
module half_joint_ring(z0, h, th, extra=0) {{
    ring_th = extra > 0 ? half_joint_groove_th() : half_joint_tongue_th();
    outer_w = inner_w + 2 * ring_th;
    outer_l = inner_l + 2 * ring_th;
    outer_r = max(corner_r - max_wall + ring_th, 0.1);
    inner_r = max(corner_r - max_wall, 0.1);
    cavity_overlap = extra > 0 ? half_joint_cavity_overlap_eps : 0;
    inner_cut_w = max(inner_w - 2 * cavity_overlap, 0.1);
    inner_cut_l = max(inner_l - 2 * cavity_overlap, 0.1);
    inner_cut_r = max(inner_r - cavity_overlap, 0.1);
    translate([inner_x, inner_y, z0])
        difference() {{
            case_box(outer_w, outer_l, max(h, 0.1), outer_r);
            translate([0, 0, -0.12])
                case_box(inner_cut_w, inner_cut_l, max(h, 0.1) + 0.24, inner_cut_r);
        }}
}}

// FIX278W121: kieszenie zatrzasków z dodatnim zachodzeniem na rowek.
// FIX271M: bezpieczne kieszenie zatrzasków.
// Kulista kieszeń jest przycinana od strony zewnętrznej tak, aby zawsze
// pozostała pełna skóra ściany. Dzięki temu w górnej połówce powstaje
// wgłębienie od środka, a nie otwór przelotowy widoczny z zewnątrz.
module half_snap_lr_shape(x, y, zc, rr, socket=false, left_side=false) {{
    if (!socket)
        translate([x, y, zc]) sphere(r=rr, $fn=max($fn, 32));
    else {{
        snap_skin = max(half_joint_outer_skin(), 0.65);
        left_outer = inner_x - inner_w / 2 - wall_left;
        right_outer = inner_x + inner_w / 2 + wall_right;
        intersection() {{
            translate([x, y, zc]) sphere(r=rr, $fn=max($fn, 32));
            if (left_side)
                translate([left_outer + snap_skin - half_snap_socket_overlap_eps, -case_l, -case_h])
                    cube([2 * case_w + half_snap_socket_overlap_eps, 2 * case_l, 2 * case_h], center=false);
            else
                translate([-case_w, -case_l, -case_h])
                    cube([right_outer - snap_skin + case_w + half_snap_socket_overlap_eps, 2 * case_l, 2 * case_h], center=false);
        }}
    }}
}}

module half_snap_fb_shape(x, y, zc, rr, socket=false, front_side=false) {{
    if (!socket)
        translate([x, y, zc]) sphere(r=rr, $fn=max($fn, 32));
    else {{
        snap_skin = max(half_joint_outer_skin(), 0.65);
        front_outer = inner_y - inner_l / 2 - wall_front;
        back_outer = inner_y + inner_l / 2 + wall_back;
        intersection() {{
            translate([x, y, zc]) sphere(r=rr, $fn=max($fn, 32));
            if (front_side)
                translate([-case_w, front_outer + snap_skin - half_snap_socket_overlap_eps, -case_h])
                    cube([2 * case_w, 2 * case_l + half_snap_socket_overlap_eps, 2 * case_h], center=false);
            else
                translate([-case_w, -case_l, -case_h])
                    cube([2 * case_w, back_outer - snap_skin + case_l + half_snap_socket_overlap_eps, 2 * case_h], center=false);
        }}
    }}
}}

// W1746B3Z1: asymetryczny RIDGE typu sawtooth z prawdziwym dopasowaniem kieszeni.
// B3Z poprawił sam próg, ale przekroje pokazały klinowy luz pomiędzy rampą
// progu a gniazdem. W B3Z1 gniazdo jest budowane jako rzeczywisty negatyw
// profilu RIDGE z kontrolowanym offsetem 2D i przycięciem do zadanej głębokości.
// Dzięki temu rampa gniazda jest równoległa do rampy progu, a półka ryglująca
// pracuje pełną krawędzią zamiast tylko małym fragmentem przy dolnym uskoku.
module half_snap_ridge_profile_2d(proj, lock_depth, ridge_h_nom, shelf_z, nose_z, fuse=0) {{
    lock_root = max(proj - lock_depth, 0.03);
    polygon(points=[
        [-fuse, 0],
        [lock_root, shelf_z],
        [proj, shelf_z],
        [proj, nose_z],
        [-fuse, ridge_h_nom]
    ]);
}}

module half_snap_ridge_lr_shape(yc, z0, socket=false, left_side=false, socket_inset_override=undef) {{
    ridge_len = max(shell_snap_d + (socket ? 2 * shell_snap_clearance : 0), 3.0);
    ridge_h_nom = min(max(shell_joint_h * 0.90, 1.25), max(shell_joint_h - 0.10, 1.0));
    active_wall = left_side ? wall_left : wall_right;

    // Głębokość kieszeni nadal jest niezależna od luzu X/Y i chroniona
    // minimalnym zapasem za wypustką oraz 0.50 mm zewnętrznej skóry LID.
    ridge_socket_min_depth = shell_snap_projection + 0.05;
    ridge_socket_max_depth = max(active_wall - half_joint_tongue_th() - 0.50, 0.0);
    ridge_body_proj = max(shell_snap_projection, 0.10);
    // legacy depth clamp kept independent from X/Y clearance:
    // ? min(max(shell_snap_socket_depth, ridge_socket_min_depth), ridge_socket_max_depth)
    ridge_socket_proj = min(max(shell_snap_socket_depth, ridge_socket_min_depth), ridge_socket_max_depth);

    // Właściwe ryglowanie odbywa się na dolnej półce. Kształt progu zostaje
    // identyczny jak w B3Z; poprawiamy wyłącznie dopasowanie kieszeni.
    ridge_lock_depth = min(max(shell_snap_projection * 0.60, 0.20), min(0.32, shell_snap_projection - 0.05));
    ridge_shelf_z = ridge_h_nom * 0.24;
    ridge_nose_z = ridge_h_nom * 0.38;

    // W B3Z1 luz Z i X/Y gniazda jest realizowany przez offset 2D profilu.
    // Pozwala to utrzymać równoległą rampę i prawdziwy negatyw sawtooth.
    ridge_z_clear = socket ? min(max(shell_snap_clearance, 0.04), 0.10) : 0;
    zbase = z0 + max((shell_joint_h - ridge_h_nom) / 2, 0.05);

    ring_th = half_joint_tongue_th();
    x_face = left_side ? (inner_x - inner_w / 2 - ring_th) : (inner_x + inner_w / 2 + ring_th);
    // Kompensacja fizycznie większego LID przesuwa wyłącznie gniazdo do środka.
    requested_socket_inset = is_undef(socket_inset_override)
        ? shell_snap_socket_inset
        : socket_inset_override;
    socket_inset = socket ? min(max(requested_socket_inset, 0), 0.20) : 0;
    x_place = x_face + (socket ? (left_side ? socket_inset : -socket_inset) : 0);

    // rotate([90,0,0]) mapuje płaszczyznę XY profilu na XZ i ekstruduje wzdłuż Y.
    translate([x_place, yc + ridge_len / 2, zbase])
        if (left_side)
            mirror([1,0,0])
                rotate([90,0,0]) linear_extrude(height=ridge_len, convexity=6)
                    if (socket)
                        intersection() {{
                            offset(delta=shell_snap_clearance)
                                half_snap_ridge_profile_2d(
                                    ridge_body_proj,
                                    ridge_lock_depth,
                                    ridge_h_nom,
                                    ridge_shelf_z,
                                    ridge_nose_z,
                                    half_snap_socket_overlap_eps
                                );
                            translate([-half_snap_socket_overlap_eps, -ridge_z_clear])
                                square([
                                    ridge_socket_proj + 2 * half_snap_socket_overlap_eps,
                                    ridge_h_nom + 2 * ridge_z_clear + 2 * half_snap_socket_overlap_eps
                                ]);
                        }}
                    else
                        half_snap_ridge_profile_2d(
                            ridge_body_proj,
                            ridge_lock_depth,
                            ridge_h_nom,
                            ridge_shelf_z,
                            ridge_nose_z,
                            half_cgal_fuse_eps
                        );
        else
            rotate([90,0,0]) linear_extrude(height=ridge_len, convexity=6)
                if (socket)
                    intersection() {{
                        offset(delta=shell_snap_clearance)
                            half_snap_ridge_profile_2d(
                                ridge_body_proj,
                                ridge_lock_depth,
                                ridge_h_nom,
                                ridge_shelf_z,
                                ridge_nose_z,
                                half_snap_socket_overlap_eps
                            );
                        translate([-half_snap_socket_overlap_eps, -ridge_z_clear])
                            square([
                                ridge_socket_proj + 2 * half_snap_socket_overlap_eps,
                                ridge_h_nom + 2 * ridge_z_clear + 2 * half_snap_socket_overlap_eps
                            ]);
                    }}
                else
                    half_snap_ridge_profile_2d(
                        ridge_body_proj,
                        ridge_lock_depth,
                        ridge_h_nom,
                        ridge_shelf_z,
                        ridge_nose_z,
                        half_cgal_fuse_eps
                    );
}}

// Punktowe wypustki zatrzaskowe na zewnętrznej stronie pióra.
// Po złożeniu wskakują w kuliste, nieprzelotowe kieszenie górnej połówki.
module half_snap_detents(z0, socket=false) {{
    r = max(shell_snap_d / 2, 0.25);
    proj = min(max(shell_snap_projection, 0.05), 2 * r - 0.05);
    rr = socket ? r + shell_snap_clearance : r;
    ring_th = half_joint_tongue_th();
    // FIX278W121: kula nie może stykać się dokładnie ze spodem/płaszczyzną
    // podziału. Ten sam offset stosujemy dla wypustki i kieszeni, więc ich
    // wzajemne położenie oraz luz pozostają niezmienione.
    zc = z0 + min(max(shell_joint_h * 0.55, r), max(shell_joint_h - 0.15, r)) + half_snap_plane_eps;

    x_right_face = inner_x + inner_w / 2 + ring_th;
    x_left_face  = inner_x - inner_w / 2 - ring_th;
    y_back_face  = inner_y + inner_l / 2 + ring_th;
    y_front_face = inner_y - inner_l / 2 - ring_th;

    // Środek kuli jest częściowo schowany w piórze.
    x_right = x_right_face - (r - proj);
    x_left  = x_left_face  + (r - proj);
    y_back  = y_back_face  - (r - proj);
    y_front = y_front_face + (r - proj);

    // Jeżeli panel FRONT lub BACK jest wpuszczany od zewnątrz, nie wolno
    // umieszczać zatrzasku na tej ścianie. Wtedy automatycznie rozkładamy
    // po dwa zatrzaski na LEFT i RIGHT, aby zachować pewne zamknięcie.
    front_integrated_blocks_end = front_panel_enabled && front_panel_integrated
        && (front_panel_z - front_panel_h / 2 <= z0 + shell_joint_h + shell_joint_clearance)
        && (front_panel_z + front_panel_h / 2 >= z0 - shell_joint_clearance);
    back_integrated_blocks_end = back_panel_enabled && back_panel_integrated
        && (back_panel_z - back_panel_h / 2 <= z0 + shell_joint_h + shell_joint_clearance)
        && (back_panel_z + back_panel_h / 2 >= z0 - shell_joint_clearance);
    panel_blocks_end = front_panel_from_front || back_panel_from_front
        || front_integrated_blocks_end || back_integrated_blocks_end;
    side_y1 = inner_y - inner_l * 0.25;
    side_y2 = inner_y + inner_l * 0.25;

    if (shell_snap_lr) {{
        if (panel_blocks_end) {{
            if (shell_snap_ridge_enabled) {{
                half_snap_ridge_lr_shape(side_y1, z0, socket, true);
                half_snap_ridge_lr_shape(side_y2, z0, socket, true);
                half_snap_ridge_lr_shape(side_y1, z0, socket, false);
                half_snap_ridge_lr_shape(side_y2, z0, socket, false);
            }} else {{
                half_snap_lr_shape(x_left, side_y1, zc, rr, socket, true);
                half_snap_lr_shape(x_left, side_y2, zc, rr, socket, true);
                half_snap_lr_shape(x_right, side_y1, zc, rr, socket, false);
                half_snap_lr_shape(x_right, side_y2, zc, rr, socket, false);
            }}
        }} else {{
            if (shell_snap_ridge_enabled) {{
                half_snap_ridge_lr_shape(inner_y, z0, socket, true);
                half_snap_ridge_lr_shape(inner_y, z0, socket, false);
            }} else {{
                half_snap_lr_shape(x_left, inner_y, zc, rr, socket, true);
                half_snap_lr_shape(x_right, inner_y, zc, rr, socket, false);
            }}
        }}
    }}
    if (shell_snap_fb) {{
        if (!front_panel_from_front)
            half_snap_fb_shape(inner_x, y_front, zc, rr, socket, true);
        if (!back_panel_from_front)
            half_snap_fb_shape(inner_x, y_back, zc, rr, socket, false);
    }}
}}


// W1746B3 --------------------------------------------------------------------
// Dwa tryby zatrzasku wspornikowego:
//   shell_cantilever_outward=1 (domyślny B3): języczek jest zewnętrzną skórą LID,
//   odgina się NA ZEWNĄTRZ i zachodzi w płytką kieszeń BODY. Nie zajmuje PCB.
//   shell_cantilever_outward=0: zgodnościowy tryb B2 (języczek BODY do wnętrza).
function half_cantilever_outer_skin(wall_th) = min(max(0.65, shell_cantilever_clearance + 0.35), max(wall_th - 0.35, 0.35));
// W1746B3G: mocniejszy przekrój zatrzasku. Poprzednia geometria ograniczała
// języczek do 36% ściany, a hak 0.7 mm przy ścianie 2.2 mm do ok. 0.35 mm.
// Teraz osobno rezerwujemy bezpieczną skórę BODY oraz niewielki luz w osi X,
// dzięki czemu zadane 0.7–0.8 mm jest rzeczywistym zaczepieniem, a nie tylko wartością UI.
function half_cantilever_b3_receiver_skin(wall_th) = min(max(0.35, wall_th * 0.15), max(wall_th - 0.70, 0.30));
function half_cantilever_b3_depth_clearance() = min(max(shell_cantilever_clearance * 0.25, 0.04), 0.08);
function half_cantilever_b3_tongue_d(wall_th) =
    max(0.50, min(
        max(shell_cantilever_t, 0.65),
        max(wall_th * 0.40, 0.70),
        max(wall_th - half_cantilever_b3_receiver_skin(wall_th) - half_cantilever_b3_depth_clearance() - 0.14, 0.50)
    ));
function half_cantilever_b3_hook_cap(wall_th) = max(
    wall_th - half_cantilever_b3_tongue_d(wall_th) - half_cantilever_b3_receiver_skin(wall_th) - half_cantilever_b3_depth_clearance() - 0.02,
    0.10
);
function half_cantilever_b3_overlap() = max(shell_cantilever_anchor, max(shell_cantilever_hook_h, 0.45) + 0.70);

// -------------------------- B2 compatibility -------------------------------
module half_cantilever_lr_tab(split_z, y_pos, left_side=false) {{
    active_wall = left_side ? wall_left : wall_right;
    inner_face = left_side ? (-case_w / 2 + wall_left) : (case_w / 2 - wall_right);
    inward = left_side ? 1 : -1;
    t = max(shell_cantilever_t, 0.55);
    w = max(shell_cantilever_w, 2.0);
    anchor = max(shell_cantilever_anchor, 0.6);
    z_base = max(split_z - anchor, bottom + 0.15);
    roof_limit = case_h - shell_upper_top_th - 0.65;
    z_top = min(z_base + max(shell_cantilever_len, anchor + 2.0), roof_limit);
    beam_h = max(z_top - z_base, 1.2);
    fuse = min(0.08, t / 4);
    beam_gap = min(max(shell_cantilever_clearance * 0.35, 0.04), 0.14);
    x_center = inner_face + inward * (beam_gap + t / 2);
    beam_wall_face = inner_face + inward * beam_gap;
    hook_h = min(max(shell_cantilever_hook_h, 0.45), max(beam_h * 0.34, 0.45));
    hook_p = min(max(shell_cantilever_hook, 0.10), max(active_wall - half_cantilever_outer_skin(active_wall) - 0.10, 0.10));
    hook_z0 = z_top - hook_h;
    hook_z1 = z_top - 0.10;
    anchor_h = max(min(split_z - z_base + 0.10, beam_h), 0.30);
    anchor_depth = beam_gap + t + fuse;
    anchor_center = inner_face + inward * ((beam_gap + t - fuse) / 2);
    union() {{
        translate([x_center, y_pos, z_base + beam_h / 2]) cube([t, w, beam_h], center=true);
        translate([anchor_center, y_pos, z_base + anchor_h / 2]) cube([anchor_depth, w, anchor_h], center=true);
        if (hook_p > 0.09) hull() {{
            if (left_side) {{
                translate([(beam_wall_face + (inner_face - hook_p)) / 2, y_pos, hook_z0 + 0.09]) cube([beam_gap + hook_p + 0.06, w, 0.18], center=true);
                translate([beam_wall_face - 0.035, y_pos, hook_z1 - 0.07]) cube([0.07, w, 0.14], center=true);
            }} else {{
                translate([(beam_wall_face + (inner_face + hook_p)) / 2, y_pos, hook_z0 + 0.09]) cube([beam_gap + hook_p + 0.06, w, 0.18], center=true);
                translate([beam_wall_face + 0.035, y_pos, hook_z1 - 0.07]) cube([0.07, w, 0.14], center=true);
            }}
        }}
    }}
}}

module half_cantilever_lr_receiver_cut(split_z, y_pos, left_side=false) {{
    active_wall = left_side ? wall_left : wall_right;
    inner_face = left_side ? (-case_w / 2 + wall_left) : (case_w / 2 - wall_right);
    anchor = max(shell_cantilever_anchor, 0.6);
    z_base = max(split_z - anchor, bottom + 0.15);
    roof_limit = case_h - shell_upper_top_th - 0.65;
    z_top = min(z_base + max(shell_cantilever_len, anchor + 2.0), roof_limit);
    beam_h = max(z_top - z_base, 1.2);
    hook_h = min(max(shell_cantilever_hook_h, 0.45), max(beam_h * 0.34, 0.45));
    skin = half_cantilever_outer_skin(active_wall);
    pocket_d = min(max(shell_cantilever_hook + shell_cantilever_clearance + 0.16, 0.20), max(active_wall - skin, 0.12));
    pocket_w = max(shell_cantilever_w + 2 * shell_cantilever_clearance, 2.2);
    pocket_h = max(hook_h + 2 * shell_cantilever_clearance + 0.18, 0.65);
    pocket_z = z_top - hook_h / 2;
    if (pocket_d > 0.10) {{
        if (left_side) translate([inner_face - pocket_d / 2 + 0.03, y_pos, pocket_z]) cube([pocket_d + 0.06, pocket_w, pocket_h], center=true);
        else translate([inner_face + pocket_d / 2 - 0.03, y_pos, pocket_z]) cube([pocket_d + 0.06, pocket_w, pocket_h], center=true);
    }}
}}

// -------------------------- B3A outward LID --------------------------------
// B3A: odbiornik BODY jest lokalny. Dolna końcówka języczka zwęża się do
// krótkiego trzpienia, dzięki czemu w BODY nie powstają długie poziome rowki.
// Hak ma rampę najazdową i płaski próg blokujący. Szczeliny odciążające LID
// kończą się okrągło przy nasadzie języczka, aby ograniczyć koncentrację naprężeń.
function half_cantilever_b3_neck_w() = shell_cantilever_old_body_compat
    ? max(min(shell_cantilever_w * 0.66, 4.6), 3.5)  // dokładny profil B3G / stary BODY
    : max(min(shell_cantilever_w * 0.68, 4.8), 3.5);
function half_cantilever_b3_slot_w() = min(max(0.48, shell_cantilever_clearance + 0.24), 0.80);
// W1746B3P: fizyczny test wykazał pęknięcie ramienia kilka mm od haka.
// Nasada dostaje większy promień, rozszerzenie w Y oraz stopniowe przejście
// grubości zamiast ostrej poprzecznej krawędzi końca reliefu.
function half_cantilever_b3_root_r() = max(half_cantilever_b3_slot_w() * 0.85, 0.45);
function half_cantilever_b3_root_zone(w) = min(max(3.0, w * 0.52), 3.8);
function half_cantilever_b3_root_flare(w) = min(max(0.90, w * 0.17), 1.35);
// Luz montażowy trzpienia może pozostać większy, ale sama kieszeń ryglująca
// haka ma ciaśniejszy luz — daje wyraźniejsze zwolnienie rampy i „klik”.
function half_cantilever_b3_latch_clearance() = min(max(shell_cantilever_clearance * 0.72, 0.12), 0.17);

// Dodatni fragment: tylko lokalna końcówka języczka poniżej styku oraz klin haka.
// Część elastyczna powyżej styku powstaje z istniejącej ściany LID po wycięciu
// dwóch szczelin bocznych i odciążenia od strony wnętrza.
module half_cantilever_b3_lid_extension(split_z, y_pos, left_side=false) {{
    active_wall = left_side ? wall_left : wall_right;
    outer_face = left_side ? (-case_w / 2) : (case_w / 2);
    inward = left_side ? 1 : -1;
    tongue_d = half_cantilever_b3_tongue_d(active_wall);
    receiver_skin = half_cantilever_b3_receiver_skin(active_wall);
    depth_clr = half_cantilever_b3_depth_clearance();
    w = max(shell_cantilever_w, 2.0);
    neck_w = min(half_cantilever_b3_neck_w(), w);
    overlap = half_cantilever_b3_overlap();
    clr = max(shell_cantilever_clearance, 0.0);
    hook_h = min(max(shell_cantilever_hook_h, 0.45), max(overlap - 0.35, 0.45));
    hook_p = min(max(shell_cantilever_hook, 0.12), half_cantilever_b3_hook_cap(active_wall));
    fuse = 0.14;
    x_center = outer_face + inward * tongue_d / 2;
    z0 = split_z - overlap;
    taper_h = min(max(0.36, shell_cantilever_clearance + 0.14), max(overlap * 0.38, 0.36));

    // Zwężony trzpień zachodzi na BODY. Tuż przy styku przechodzi łagodnie
    // z pełnej szerokości języczka w węższy odcinek zaczepowy.
    if (overlap > taper_h + 0.10)
        translate([x_center, y_pos, z0 + (overlap - taper_h) / 2])
            cube([tongue_d, neck_w, overlap - taper_h + 0.02], center=true);
    hull() {{
        translate([x_center, y_pos, split_z - taper_h + 0.06])
            cube([tongue_d, neck_w, 0.12], center=true);
        translate([x_center, y_pos, split_z + fuse - 0.06])
            cube([tongue_d, w, 0.12], center=true);
    }}

    // Hak: dolna strona jest rampą 35–45° w praktycznym zakresie wymiarów.
    // Górna cienka półka tworzy wyraźny próg blokujący po wskoczeniu do kieszeni.
    hook_z0 = z0 + 0.16;
    hook_z1 = min(z0 + hook_h, split_z - 0.16);
    base_x = outer_face + inward * tongue_d;
    hook_w = max(neck_w - 0.10, 3.2);
    lock_h = min(max(0.34, hook_h * 0.28), 0.48);
    if (hook_p > 0.10 && hook_z1 > hook_z0 + 0.16) {{
        hull() {{
            translate([base_x + inward * 0.035, y_pos, hook_z0 + 0.055])
                cube([0.07, hook_w, 0.11], center=true);
            translate([base_x + inward * hook_p / 2, y_pos, hook_z1 - 0.09])
                cube([hook_p, hook_w, 0.18], center=true);
        }}
        // W1746B3G: Płaska półka zatrzaskowa / rzeczywisty próg blokujący ma co najmniej ~0.28 mm,
        // więc jest drukowalny przy typowej warstwie 0.20 mm i daje wyraźny „klik”.
        translate([base_x + inward * hook_p / 2, y_pos, hook_z1 - lock_h / 2])
            cube([hook_p, hook_w, lock_h], center=true);
    }}
}}

module half_cantilever_b3_lid_relief_cut(split_z, y_pos, left_side=false) {{
    active_wall = left_side ? wall_left : wall_right;
    outer_face = left_side ? (-case_w / 2) : (case_w / 2);
    inner_face = outer_face + (left_side ? 1 : -1) * active_wall;
    inward = left_side ? 1 : -1;
    tongue_d = half_cantilever_b3_tongue_d(active_wall);
    w = max(shell_cantilever_w, 2.0);
    slot_w = half_cantilever_b3_slot_w();
    root_r = half_cantilever_b3_root_r();
    root_zone = half_cantilever_b3_root_zone(w);
    root_flare = half_cantilever_b3_root_flare(w);
    roof_limit = case_h - shell_upper_top_th - 0.55;
    flex_top = min(split_z + max(shell_cantilever_len, 3.0), roof_limit);
    cut_h = max(flex_top - split_z, 1.4);
    root_start = max(split_z + 0.80, flex_top - root_zone);

    // Główna część odciążenia: pozostawia zewnętrzną sprężystą skórę.
    // Kończy się PRZED nasadą; ostatnie ~3 mm są klinem, który płynnie
    // zwiększa grubość języczka do pełnej ściany.
    relief_d = max(active_wall - tongue_d + 0.16, 0.18);
    relief_x = outer_face + inward * (tongue_d + relief_d / 2 - 0.08);
    main_h = max(root_start - split_z, 0.35);
    translate([relief_x, y_pos, split_z + main_h / 2 - 0.04])
        cube([relief_d, w, main_h + 0.12], center=true);

    // Taper grubości przy korzeniu: głęboki relief przechodzi do bardzo płytkiego
    // wybrania przy wewnętrznej powierzchni. Brak ostrego karbu poprzecznego.
    tip_d = min(max(0.12, active_wall * 0.06), 0.18);
    tip_x = inner_face - inward * tip_d / 2;
    hull() {{
        translate([relief_x, y_pos, root_start + 0.06])
            cube([relief_d, w, 0.12], center=true);
        translate([tip_x, y_pos, flex_top - 0.08])
            cube([tip_d, w + 2 * root_flare * 0.45, 0.16], center=true);
    }}

    // Szczeliny boczne są proste w części roboczej, ale w strefie nasady
    // odchodzą na zewnątrz. Języczek rozszerza się więc z w do w+2*flare.
    for (dy = [-1, 1]) {{
        slot_y = y_pos + dy * (w / 2 + slot_w / 2);
        flare_y = y_pos + dy * (w / 2 + root_flare + slot_w / 2);
        straight_h = max(root_start - split_z, 0.45);
        translate([outer_face + inward * active_wall / 2, slot_y, split_z + straight_h / 2 - 0.04])
            cube([active_wall + 0.24, slot_w, straight_h + 0.12], center=true);
        hull() {{
            translate([outer_face + inward * active_wall / 2, slot_y, root_start + root_r * 0.35])
                rotate([0, 90, 0]) cylinder(h=active_wall + 0.28, r=max(slot_w/2,0.22), center=true, $fn=max(12, min($fn, 24)));
            translate([outer_face + inward * active_wall / 2, flare_y, flex_top - root_r])
                rotate([0, 90, 0]) cylinder(h=active_wall + 0.28, r=root_r, center=true, $fn=max(12, min($fn, 24)));
        }}
    }}
}}

module half_cantilever_b3_body_receiver_cut(split_z, y_pos, left_side=false) {{
    active_wall = left_side ? wall_left : wall_right;
    outer_face = left_side ? (-case_w / 2) : (case_w / 2);
    inward = left_side ? 1 : -1;
    tongue_d = half_cantilever_b3_tongue_d(active_wall);
    receiver_skin = half_cantilever_b3_receiver_skin(active_wall);
    depth_clr = half_cantilever_b3_depth_clearance();
    w = max(shell_cantilever_w, 2.0);
    neck_w = min(half_cantilever_b3_neck_w(), w);
    overlap = half_cantilever_b3_overlap();
    clr = max(shell_cantilever_clearance, 0.0);
    hook_h = min(max(shell_cantilever_hook_h, 0.45), max(overlap - 0.35, 0.45));
    latch_clr = half_cantilever_b3_latch_clearance();
    hook_p = min(max(shell_cantilever_hook, 0.12), half_cantilever_b3_hook_cap(active_wall));

    // B3A: oba wybrania są ściśle lokalne pod jednym zatrzaskiem.
    // Pierwsze daje luz tylko zwężonemu trzpieniowi, drugie jest głębszą
    // kieszenią haka. Nie ma już szerokiego kanału na pełną szerokość języczka.
    stem_d = min(tongue_d + depth_clr + 0.04, max(active_wall - receiver_skin, 0.25));
    stem_w = neck_w + 2 * clr + 0.12;
    stem_z0 = split_z - overlap - clr - 0.05;
    stem_h = overlap + clr + 0.14;
    translate([outer_face + inward * stem_d / 2, y_pos, stem_z0 + stem_h / 2])
        cube([stem_d + 0.05, stem_w, stem_h], center=true);

    hook_w = max(neck_w - 0.10, 3.2);
    latch_d = min(tongue_d + hook_p + depth_clr + 0.04, max(active_wall - receiver_skin, stem_d));
    // W1746B3P: przy zgodności ze starym BODY odtwarzamy dokładnie obrys
    // kieszeni B3G. Nowy LID zachowuje taper nasady B3N, ale część współpracująca
    // z już wydrukowanym dołem nie dostaje ciaśniejszego odbiornika B3N.
    latch_w = shell_cantilever_old_body_compat ? (hook_w + 2 * clr + 0.14) : (hook_w + 2 * latch_clr + 0.10);
    latch_h = shell_cantilever_old_body_compat ? (hook_h + 2 * clr + 0.16) : (hook_h + 2 * latch_clr + 0.10);
    latch_z = split_z - overlap + 0.16 + hook_h / 2;
    translate([outer_face + inward * latch_d / 2, y_pos, latch_z])
        cube([latch_d + 0.05, latch_w, latch_h], center=true);
}}

module half_cantilever_b3_lid_extensions(split_z) {{
    if (shell_cantilever_left_1_active)  half_cantilever_b3_lid_extension(split_z, shell_cantilever_left_y1, true);
    if (shell_cantilever_left_2_active)  half_cantilever_b3_lid_extension(split_z, shell_cantilever_left_y2, true);
    if (shell_cantilever_right_1_active) half_cantilever_b3_lid_extension(split_z, shell_cantilever_right_y1, false);
    if (shell_cantilever_right_2_active) half_cantilever_b3_lid_extension(split_z, shell_cantilever_right_y2, false);
}}
module half_cantilever_b3_lid_relief_cuts(split_z) {{
    if (shell_cantilever_left_1_active)  half_cantilever_b3_lid_relief_cut(split_z, shell_cantilever_left_y1, true);
    if (shell_cantilever_left_2_active)  half_cantilever_b3_lid_relief_cut(split_z, shell_cantilever_left_y2, true);
    if (shell_cantilever_right_1_active) half_cantilever_b3_lid_relief_cut(split_z, shell_cantilever_right_y1, false);
    if (shell_cantilever_right_2_active) half_cantilever_b3_lid_relief_cut(split_z, shell_cantilever_right_y2, false);
}}
module half_cantilever_b3_body_receiver_cuts(split_z) {{
    if (shell_cantilever_left_1_active)  half_cantilever_b3_body_receiver_cut(split_z, shell_cantilever_left_y1, true);
    if (shell_cantilever_left_2_active)  half_cantilever_b3_body_receiver_cut(split_z, shell_cantilever_left_y2, true);
    if (shell_cantilever_right_1_active) half_cantilever_b3_body_receiver_cut(split_z, shell_cantilever_right_y1, false);
    if (shell_cantilever_right_2_active) half_cantilever_b3_body_receiver_cut(split_z, shell_cantilever_right_y2, false);
}}

module half_cantilever_tabs(split_z) {{
    if (!shell_cantilever_outward) {{
        if (shell_cantilever_left_1_active)  half_cantilever_lr_tab(split_z, shell_cantilever_left_y1, true);
        if (shell_cantilever_left_2_active)  half_cantilever_lr_tab(split_z, shell_cantilever_left_y2, true);
        if (shell_cantilever_right_1_active) half_cantilever_lr_tab(split_z, shell_cantilever_right_y1, false);
        if (shell_cantilever_right_2_active) half_cantilever_lr_tab(split_z, shell_cantilever_right_y2, false);
    }}
}}
module half_cantilever_receiver_cuts(split_z) {{
    if (!shell_cantilever_outward) {{
        if (shell_cantilever_left_1_active)  half_cantilever_lr_receiver_cut(split_z, shell_cantilever_left_y1, true);
        if (shell_cantilever_left_2_active)  half_cantilever_lr_receiver_cut(split_z, shell_cantilever_left_y2, true);
        if (shell_cantilever_right_1_active) half_cantilever_lr_receiver_cut(split_z, shell_cantilever_right_y1, false);
        if (shell_cantilever_right_2_active) half_cantilever_lr_receiver_cut(split_z, shell_cantilever_right_y2, false);
    }}
}}

// FIX271K: lokalne obejście pióra/rowka dla otworów panelowych.
module panel_seam_hole_cuts(split_z) {{
    band_h = max(shell_joint_h + shell_joint_clearance + 1.0, 2.0);
    intersection() {{
        union() {{
                {params["panel_seam_hole_cuts_scad"]}
        }}
        translate([-case_w, -case_l, split_z - band_h / 2])
            cube([2 * case_w, 2 * case_l, band_h], center=false);
    }}
}}

module half_lower_global() {{
    split_safe = min(max(shell_split_z, bottom + 0.4), case_h - 0.4);
    top_th_for_overlap = min(max(shell_upper_top_th, 0.8), max(case_h - split_safe - 0.4, 0.8));
    lid_plane_for_overlap = case_h - top_th_for_overlap;

    union() {{
    // FIX269E:
    // Panel może przecinać linię podziału dwóch połówek. W takim przypadku
    // górne obrzeże / pióro dolnej połówki nie może przechodzić przez światło
    // panelu, ponieważ element osadzony w dużym otworze panelowym kolidowałby
    // z poprzeczką na styku połówek.
    //
    // Cały zespół dolnej połówki (BODY + pióro + zatrzaski) jest więc objęty
    // wspólnym difference(). panel_recess_cuts() wycina obrzeże tylko wtedy,
    // gdy rzeczywisty zakres panelu przecina shell_split_z. Poza panelem
    // pierścień połączenia pozostaje ciągły.
    difference() {{
        union() {{
            // Zachowuje całą istniejącą geometrię BODY, ale tylko poniżej linii podziału.
            intersection() {{
                body();
                half_clip(0, split_safe);
            }}

            // W1746A1: pełny „udawany panel” należy do BODY. Jeśli wychodzi
            // ponad standardową linię podziału, dokładamy z body() tylko jego
            // obrys ponad split. Dzięki temu panel nie jest przecięty na dwie STL.
            intersection() {{
                body();
                integrated_panel_lower_owner_clip(split_safe);
            }}

            // FIX278W1715O: zewnętrzny wypukły napis BOTTOM wystaje poniżej Z=0.
            // half_clip(0, split_safe) odcinał całą widoczną część napisu i
            // zostawiał tylko 0.10 mm wtopienia. Dodajemy wyłącznie te napisy
            // ponownie po przycięciu BODY; pozostałe wypukłości pozostają bez zmian.
            {params["bottom_text_raised_scad"]}

            // FIX271L: lokalne obejścia dotyczą wyłącznie pióra dolnej połówki.
            // Nie wolno odejmować pełnego walca/kształtu od całej skorupy, bo
            // powodowało to otwory przelotowe w górnej części na linii łączenia.
            // Tutaj nacinamy tylko dodawane pióro; ściana BODY pozostaje pełna.
            if (shell_joint_enabled)
                difference() {{
                    // FIX278W121: pióro jest minimalnie wtopione w skorupę BODY.
                    // Wcześniej zaczynało się dokładnie na Z=split_safe, co
                    // pozostawiało współpłaszczyznową granicę widoczną w STL
                    // jako klastry krawędzi wielokrotnych w narożnikach.
                    half_joint_ring(
                        split_safe - half_cgal_fuse_eps,
                        shell_joint_h + half_cgal_fuse_eps,
                        shell_joint_th,
                        0
                    );
                    panel_seam_hole_cuts(split_safe);
                    // W1746A1: w miejscu panelu należącego do BODY pióro nie
                    // może przecinać jego pełnej, pionowej płaszczyzny.
                    integrated_panel_upper_clearance_cuts();
                }}
            // Zatrzaski wymagają aktywnego pióra/rowka.
            if (shell_joint_enabled && shell_snap_enabled && !shell_cantilever_enabled)
                half_snap_detents(split_safe, false);
            // W1746B: języczki są częścią dolnego BODY; pióro pozostaje prowadzeniem.
            if (shell_joint_enabled && shell_cantilever_enabled && !shell_cantilever_outward)
                half_cantilever_tabs(split_safe);
        }}

        // Powtórne zastosowanie wycięć panelowych jest celowe: body() miało je
        // już wycięte, ale pióro i zatrzaski są dodawane później. Tutaj wycinamy
        // właśnie te później dodane elementy w świetle panelu.
        panel_recess_cuts();
        panel_back_clearance_cuts();
        // W1746A6: half_lower dodaje po body() jeszcze pióro/zatrzaski, więc
        // finalny przelot panelu scalonego powtarzamy również na gotowej połówce.
        integrated_panel_final_through_cuts();
        // W1746B3: płytkie kieszenie dla zewnętrznych języczków LID są wycinane z BODY.
        if (shell_joint_enabled && shell_cantilever_enabled && shell_cantilever_outward)
            half_cantilever_b3_body_receiver_cuts(split_safe);
        // FIX271L: brak globalnego wycinania panel_seam_hole_cuts().
        // Lokalne obejście zostało ograniczone do samego pióra powyżej.
        // Dzięki temu w ścianie dolnej połówki nie powstają otwory przelotowe.
    }}

    }}
}}

module half_upper_shell_global() {{
    split_safe = min(max(shell_split_z, bottom + 0.4), case_h - shell_upper_top_th - 0.4);
    top_th_safe = min(max(shell_upper_top_th, 0.8), max(case_h - split_safe - 0.4, 0.8));
    lid_plane_z = case_h - top_th_safe;

    union() {{
    difference() {{
        union() {{
            difference() {{
                intersection() {{
                    case_box(case_w, case_l, case_h, corner_r);
                    half_clip(split_safe, case_h);
                }}
                // Wydrążenie od linii podziału do spodniej powierzchni dachu.
                translate([inner_x, inner_y, split_safe - 0.1])
                    case_box(
                        inner_w,
                        inner_l,
                        max(case_h - top_th_safe - split_safe + 0.2, 0.1),
                        max(corner_r - max_wall, 0.1)
                    );
                // Otwory i napisy ścienne BODY działają również na górnej połówce.
                {params["body_holes_scad"]}
                {params["body_text_cut_scad"]}

                // FIX267D: jeżeli panel FRONT/BACK albo jego kieszeń przecina linię
                // podziału, to samo wycięcie musi zostać wykonane również w górnej
                // połówce. Dolna część jest już wycinana przez body() przycięte do
                // half_lower. Te same globalne wycięcia, zastosowane tutaj przed
                // przesunięciem half_upper do Z=0, automatycznie dzielą okno dokładnie
                // na poziomie shell_split_z.
                panel_recess_cuts();
                integrated_panel_wall_cuts();
                panel_back_clearance_cuts();
            }}

            // FIX267D: prowadnice, dociski i ograniczniki paneli także mogą przecinać
            // linię podziału. Dodajemy do górnej połówki wyłącznie ich fragment leżący
            // powyżej podziału; część dolna pozostaje w half_lower przez body().
            intersection() {{
                panel_side_rails();
                half_clip(split_safe, case_h);
            }}

            // FIX266G: funkcje spodniej strony LID należą do górnej połówki.
            // Nie dodajemy klasycznego rantu LID, ponieważ jego rolę pełnią ściany górnej skorupy.
            translate([0, 0, lid_plane_z]) {{
                lid_snap_tabs();
                lid_panel_slide_locks();
                lid_display_mount_centered();
                // A50H8: ukryty zawias jest dokładany po wycięciu gniazda klapki.
                {params["lid_raised_scad"]}
                {params["lid_text_raised_scad"]}
            }}

            // Wypukłości ścienne BODY przycięte do zakresu górnej połówki.
            intersection() {{
                union() {{
                    {params["body_raised_scad"]}
                    {params["body_text_raised_scad"]}
                }}
                half_clip(split_safe, case_h);
            }}

            // W1746B3: końcówki zewnętrznych języczków należą do LID i zachodzą na BODY.
            if (shell_joint_enabled && shell_cantilever_enabled && shell_cantilever_outward)
                half_cantilever_b3_lid_extensions(split_safe);
        }}

        // FIX266G: wszystkie wycięcia wykonywane dotąd w LID są przeniesione na dach górnej połówki.
        translate([0, 0, lid_plane_z]) {{
            if (lid_mount_holes) {{
                if (post_enabled_fl) lid_mount_cut_at(lid_hole_fl_x, lid_hole_fl_y);
                if (post_enabled_fr) lid_mount_cut_at(lid_hole_fr_x, lid_hole_fr_y);
                if (post_enabled_bl) lid_mount_cut_at(lid_hole_bl_x, lid_hole_bl_y);
                if (post_enabled_br) lid_mount_cut_at(lid_hole_br_x, lid_hole_br_y);
            }}
            lid_display_window_cut();
            tilting_tft_lid_flap_opening_cut(top_th_safe);
            tilting_tft_lid_lift_notch_cut(top_th_safe);
            tilting_tft_separate_base_mount_cuts(top_th_safe);
            tilting_tft_lid_hinge_bore_cut(top_th_safe);
            // A50H13: identyczny boczny dostęp do osi w górnej połówce.
            tilting_tft_lid_pin_access_cut(top_th_safe);
            tilting_tft_lid_cable_cut(top_th_safe);
            // A50H15S: ten sam luz PANEL_BACK dla górnej połówki.
            lid_back_panel_inward_clearance_cut();
            // Z64: światło wnęki USB-C jest subtraction przed odbudową pełnego profilu U.
            lid_inside_usb_pocket_cut(top_th_safe);
            {params["lid_holes_scad"]}
            {params["lid_text_cut_scad"]}
        }}

        // Rowek górnej połówki: szerszy i wyższy od pióra o zadany luz.
        if (shell_joint_enabled)
            half_joint_ring(
                split_safe - 0.05,
                shell_joint_h + shell_joint_clearance + 0.10,
                shell_joint_th,
                shell_joint_clearance
            );
        // Kieszenie zatrzasków są nieco większe od wypustek.
        if (shell_joint_enabled && shell_snap_enabled && !shell_cantilever_enabled)
            half_snap_detents(split_safe, true);
        // W1746B: nieprzelotowe kieszenie haka w wewnętrznej stronie LEFT/RIGHT.
        if (shell_joint_enabled && shell_cantilever_enabled && !shell_cantilever_outward)
            half_cantilever_receiver_cuts(split_safe);
        // W1746B3: szczeliny i odciążenie od wnętrza uwalniają zewnętrzną skórę LID.
        if (shell_joint_enabled && shell_cantilever_enabled && shell_cantilever_outward)
            half_cantilever_b3_lid_relief_cuts(split_safe);

        // W1746A1: panel FRONT/BACK jest w całości elementem dolnego BODY.
        // Górna połówka omija cały jego obrys (z małym luzem), więc linia
        // podziału obudowy biegnie wokół panelu zamiast przez jego środek.
        // W1746B3I: z tego głębokiego wycięcia wyłączamy wyłącznie rzeczywiste
        // cylindry słupków TFT. Ich pozycja i rozstaw nie są zmieniane.
        difference() {{
            integrated_panel_upper_clearance_cuts();
            lid_display_posts_integrated_clearance_keepout(lid_plane_z);
        }}

        // FIX271M: górna połówka zachowuje standardowy rowek oraz nieprzelotowe kieszenie zatrzasków.
        // Nie wykonujemy tu pełnych lokalnych wycięć przez ścianę.
    }}

    // A50H15Z19: wzorcowy, ręcznie poprawiony Projekt3a.stl nie zawiera
    // dodatkowego mostka BACK. To on tworzył dwa wewnętrzne schodki po bokach
    // środka, ponieważ był dodawany dopiero po wszystkich wycięciach.
    // Nie dodajemy go ponownie; zewnętrzne narożniki zamyka side_seal poniżej.
    // A50H15Z19: Projekt3a nie ma również później dokładanych bloków
    // side_seal — to one pozostawiały ostatnie dwa schodki po bokach.
    // Bazowa skorupa zachowuje narożniki; nie dokładamy tu nowej geometrii.

    // Z87: również dla górnej połówki wszystkie późniejsze dodatki tworzą
    // jeden pakiet. Kanał bolca odejmujemy RAZ, zamiast mnożyć difference().
    translate([0, 0, lid_plane_z])
        difference() {{
            union() {{
                tilting_tft_lid_closed_stops_solid(top_th_safe);

                difference() {{
                    tilting_tft_lid_zero_pocket_solid(top_th_safe);
                    // Z64: światło USB-C również w geometrii kieszeni 0° TFT.
                    lid_inside_usb_pocket_cut(top_th_safe);
                }}

                lid_inside_usb_pocket_solid(top_th_safe);

                difference() {{
                    tilting_tft_lid_hinge_solid(top_th_safe);
                    tilting_tft_lid_hinge_bore_cut(top_th_safe);
                    // A50H15Z1: brak podcięcia stałej części LID; odciążona jest ruchoma klapka.
                    tilting_tft_lid_angle_detent_pocket_cut(top_th_safe);
                    tilting_tft_lid_cable_cut(top_th_safe);
                    lid_back_panel_inward_clearance_cut();
                }}
            }}
            tilting_tft_lid_pin_access_cut(top_th_safe);

            // Z115: wyposażenie wnętrza LID-a (zwłaszcza kotwa kieszeni USB-C)
            // może sięgać aż do ściany BACK/LEFT. Jest dodawane po głównym
            // difference(), dlatego bez tego drugiego zabezpieczenia potrafiło
            // ponownie wypełnić fragment wcześniej wyciętego rowka połączenia.
            // Odejmujemy dokładnie ten sam cutter co z bazowej skorupy: pozycja
            // i wymiary kieszeni TFT/USB-C pozostają edytowalne, natomiast profil
            // współpracujący z piórem BODY jest zawsze niezmienny.
            if (shell_joint_enabled)
                translate([0, 0, -lid_plane_z])
                    half_joint_ring(
                        split_safe - 0.05,
                        shell_joint_h + shell_joint_clearance + 0.10,
                        shell_joint_th,
                        shell_joint_clearance
                    );

            // Z115: te same zasady dotyczą styku z pseudo-panelem FRONT/BACK.
            // Późno dodana półka lub kotwa USB-C nie może odbudować materiału,
            // który skorupa usunęła już pod panel, jego wpust i luz montażowy.
            // Wszystkie moduły poniżej pracują w globalnym układzie obudowy,
            // dlatego kompensujemy bieżące translate(lid_plane_z).
            translate([0, 0, -lid_plane_z]) {{
                panel_recess_cuts();
                integrated_panel_wall_cuts();
                panel_back_clearance_cuts();
                integrated_panel_upper_clearance_cuts();
            }}
        }}
    }}
}}

module half_lower() {{
    half_lower_global();
}}

module half_upper() {{
    split_safe = min(max(shell_split_z, bottom + 0.4), case_h - shell_upper_top_th - 0.4);
    translate([0, 0, -split_safe])
        half_upper_shell_global();
}}

// ============================================================================
// FIX270ZS — KUPONY TESTOWE DO SZYBKIEGO WYDRUKU
// ============================================================================

module print_test_coupon_clip(is_back=false) {{
    panel_w_eff = is_back ? back_panel_w : front_panel_w;
    panel_h_eff = is_back ? back_panel_h : front_panel_h;
    panel_x_eff = is_back ? back_panel_x : front_panel_x;
    panel_z_eff = is_back ? back_panel_z : front_panel_z;
    wall_eff = is_back ? wall_back : wall_front;

    coupon_w = min(case_w, max(30, panel_w_eff + 12));
    coupon_h = min(case_h, max(18, panel_h_eff + 12));
    coupon_z = min(max(panel_z_eff, coupon_h / 2), case_h - coupon_h / 2);
    coupon_x = min(max(panel_x_eff, -case_w / 2 + coupon_w / 2), case_w / 2 - coupon_w / 2);

    // Wycinek obejmuje ścianę, wpust panelu, prowadnice i kilka mm zapasu.
    coupon_depth = max(wall_eff + panel_recess_depth + panel_rail_d + 6, 8);
    coupon_y = is_back ? case_l / 2 - coupon_depth / 2 : -case_l / 2 + coupon_depth / 2;

    translate([coupon_x, coupon_y, coupon_z])
        cube([coupon_w, coupon_depth, coupon_h], center=true);
}}

module test_front_coupon() {{
    intersection() {{
        body();
        print_test_coupon_clip(false);
    }}
}}

module test_back_coupon() {{
    intersection() {{
        body();
        print_test_coupon_clip(true);
    }}
}}

module print_test_side_coupon_clip(is_right=false) {{
    coupon_l = min(case_l, 46);
    coupon_h = min(case_h, 32);
    coupon_z = min(max(case_h / 2, coupon_h / 2), case_h - coupon_h / 2);
    coupon_depth = max((is_right ? wall_right : wall_left) + 8, 10);
    coupon_x = is_right ? case_w / 2 - coupon_depth / 2 : -case_w / 2 + coupon_depth / 2;
    translate([coupon_x, 0, coupon_z])
        cube([coupon_depth, coupon_l, coupon_h], center=true);
}}

module test_left_coupon() {{
    intersection() {{
        body();
        print_test_side_coupon_clip(false);
    }}
}}

module test_right_coupon() {{
    intersection() {{
        body();
        print_test_side_coupon_clip(true);
    }}
}}

module test_bottom_coupon() {{
    coupon_w = min(case_w, 54);
    coupon_l = min(case_l, 54);
    coupon_h = max(bottom + 4, 7);
    intersection() {{
        body();
        translate([0, 0, coupon_h / 2])
            cube([coupon_w, coupon_l, coupon_h], center=true);
    }}
}}

module test_lid_coupon() {{
    coupon_w = min(case_w, 54);
    coupon_l = min(case_l, 54);
    coupon_h = max(lid_th + lid_rim_h + 5, 8);
    intersection() {{
        if (shell_two_halves) half_upper();
        else lid();
        translate([0, 0, case_h - coupon_h / 2])
            cube([coupon_w, coupon_l, coupon_h], center=true);
    }}
}}

// ============================================================================
// W1746B3J — WKŁADKI KONTROLEK / LIGHT-PIPE
// ============================================================================
{lightpipe_modules_scad}

// ============================================================================
// A50 — RUCHOMY EKRAN: OSOBNE CZĘŚCI DO DRUKU
// ============================================================================
{tilting_display_modules_scad}

"""

def _render_rectangular_export_scad():
    """Renderuje końcowy pipeline wyboru eksportu i assembly."""
    return f"""// ============================================================================
// WYBÓR EKSPORTU
// ============================================================================

if (export_mode == "body") {{
    if (shell_two_halves) half_lower();
    else body();
}}

if (export_mode == "half_lower") {{
    half_lower();
}}

if (export_mode == "half_upper") {{
    half_upper();
}}

if (export_mode == "lid") {{
    if (shell_two_halves) half_upper();
    else lid();
}}

// A50E: WYŁĄCZNIE podgląd Mini3D. Produkcyjny export_mode="lid" pozostaje
// samą pokrywą. Ten wariant dodaje ruchomą klapkę TFT ustawioną na prawdziwej
// osi zawiasu i pod zadanym kątem, razem z uproszczonym modelem modułu TFT.
if (export_mode == "lid_tilting_preview") {{
    if (shell_two_halves) half_upper_preview_complete();
    else lid_preview_complete();
}}

if (export_mode == "panel_front") {{
    panel_front();
}}

if (export_mode == "panel_back") {{
    panel_back();
}}

if (export_mode == "display_clamp") {{
    lid_display_clamp();
}}

if (export_mode == "display_bezel") {{
    lid_display_bezel();
}}
if (export_mode == "display_bezel_fit_test") {{
    lid_display_bezel_fit_test();
}}
if (export_mode == "display_bezel_fit_segment") {{
    lid_display_bezel_fit_segment();
}}

if (export_mode == "tilting_display_panel") {{
    tilting_display_panel_print();
}}
if (export_mode == "tilting_display_retainer") {{
    tilting_tft_retainer();
}}
if (export_mode == "tilting_display_base") {{
    tilting_display_base();
}}
if (export_mode == "tilting_display_set") {{
    tilting_display_print_set();
}}
if (export_mode == "tilting_display_pin") {{
    tilting_display_pin();
}}
if (export_mode == "tilting_display_preview") {{
    tilting_display_preview_assembly();
}}
if (export_mode == "tilting_display_section") {{
    tilting_tft_section_view();
}}
if (export_mode == "tilting_display_calibration_test") {{
    // A50H12: mały próbny wydruk pasowania TFT/zawiasu/bossa/przewodu/H8.
    tilting_tft_calibration_test();
}}
if (export_mode == "tilting_display_exploded") {{
    // A50H12: LID obok rozstrzelonego kompletu TFT — tylko podgląd diagnostyczny.
    translate([-(case_w + tilting_panel_w)/2 - 24, 0, 0])
        color([0.72,0.74,0.78,0.72]) {{ if (shell_two_halves) half_upper(); else lid(); }}
    translate([(case_w + tilting_panel_w)/2 + 24, 0, 0])
        tilting_tft_exploded_view();
}}

if (export_mode == "battery_cover") {{
    battery_bottom_cover();
}}

if (export_mode == "lightpipe" || export_mode == "lightpipe_clear") {{
    lightpipe_clear_print_set();
}}
if (export_mode == "lightpipe_holder") {{
    lightpipe_holder_print_set();
}}
if (export_mode == "lightpipe_pair") {{
    lightpipe_pair_print_set();
}}

// W1746B3J: wewnętrzne tryby używane przez exact-cache, aby wkładki
// podążały za BODY/LID również w układzie rozstrzelonym i obok siebie.
if (export_mode == "lightpipe_body_part") {{
    lightpipe_body_part();
}}
if (export_mode == "lightpipe_lid_part") {{
    lightpipe_lid_part();
}}
if (export_mode == "lightpipe_assembly") {{
    lightpipe_assembly();
}}
if (export_mode == "lightpipe_holder_body_part") {{
    lightpipe_holder_body_part();
}}
if (export_mode == "lightpipe_holder_lid_part") {{
    lightpipe_holder_lid_part();
}}
if (export_mode == "lightpipe_holder_assembly") {{
    lightpipe_holder_assembly();
}}
if (export_mode == "lightpipe_complete_assembly") {{
    lightpipe_complete_assembly();
}}

if (export_mode == "test_front") {{
    test_front_coupon();
}}

if (export_mode == "test_back") {{
    test_back_coupon();
}}

if (export_mode == "test_left") {{
    test_left_coupon();
}}

if (export_mode == "test_right") {{
    test_right_coupon();
}}

if (export_mode == "test_bottom") {{
    test_bottom_coupon();
}}

if (export_mode == "test_lid") {{
    test_lid_coupon();
}}

if (export_mode == "assembly") {{
    // FIX270V: konfigurowalny widok całości.
    body_alpha = scad_preview_style == "Półprzezroczysty" ? 0.38 : 1.0;
    lid_alpha  = scad_preview_style == "Półprzezroczysty" ? 0.38 : 1.0;
    body_color = scad_preview_style == "Jednolity" ? "gainsboro" : "lightsteelblue";
    lid_color  = scad_preview_style == "Jednolity" ? "gainsboro" : "#FFD400";
    helper_x = case_w + max(shell_preview_gap, 12) + 18;

    if (shell_two_halves) {{
        if (scad_preview_layout == "Obok siebie") {{
            if (scad_preview_show_body)
                color(body_color, body_alpha) half_lower();
            if (scad_preview_show_lid) {{
                if (scad_preview_lid_orientation == "Wnętrzem do góry")
                    translate([case_w + shell_preview_gap, 0, shell_upper_h])
                        rotate([180, 0, 0]) color(lid_color, lid_alpha) half_upper_preview_complete();
                else
                    translate([case_w + shell_preview_gap, 0, 0])
                        color(lid_color, lid_alpha) half_upper_preview_complete();
            }}
        }} else if (scad_preview_layout == "Złożone — bez szczeliny") {{
            if (scad_preview_show_body)
                color(body_color, body_alpha) half_lower();
            if (scad_preview_show_lid)
                translate([0, 0, shell_split_z])
                    color(lid_color, lid_alpha) half_upper_preview_complete();
        }} else {{
            // Pionowo — jedna nad drugą.
            if (scad_preview_show_body)
                color(body_color, body_alpha) half_lower();
            if (scad_preview_show_lid) {{
                if (scad_preview_lid_orientation == "Wnętrzem do góry")
                    translate([0, 0, shell_split_z + shell_preview_gap + shell_upper_h])
                        rotate([180, 0, 0]) color(lid_color, lid_alpha) half_upper_preview_complete();
                else
                    translate([0, 0, shell_split_z + shell_preview_gap])
                        color(lid_color, lid_alpha) half_upper_preview_complete();
            }}
        }}
    }} else {{
        // FIX278W26: klasyczna obudowa BODY + osobny LID respektuje teraz
        // dokładnie te same ustawienia układu, orientacji i szczeliny co
        // konstrukcja z dwóch poziomych połówek.
        if (scad_preview_layout == "Obok siebie") {{
            if (scad_preview_show_body)
                color(body_color, body_alpha) body();
            if (scad_preview_show_lid) {{
                if (scad_preview_lid_orientation == "Wnętrzem do góry")
                    translate([case_w + shell_preview_gap, 0, lid_th])
                        rotate([180, 0, 0]) color(lid_color, lid_alpha) lid_preview_complete();
                else
                    translate([case_w + shell_preview_gap, 0, 0])
                        color(lid_color, lid_alpha) lid_preview_complete();
            }}
        }} else if (scad_preview_layout == "Złożone — bez szczeliny") {{
            if (scad_preview_show_body)
                color(body_color, body_alpha) body();
            if (scad_preview_show_lid)
                translate([0, 0, case_h])
                    color(lid_color, lid_alpha) lid_preview_complete();
        }} else {{
            // Pionowo — LID nad BODY; shell_preview_gap jest rzeczywistą
            // szczeliną pomiędzy górą BODY i dolną płaszczyzną LID.
            if (scad_preview_show_body)
                color(body_color, body_alpha) body();
            if (scad_preview_show_lid) {{
                if (scad_preview_lid_orientation == "Wnętrzem do góry")
                    translate([0, 0, case_h + shell_preview_gap + lid_th])
                        rotate([180, 0, 0]) color(lid_color, lid_alpha) lid_preview_complete();
                else
                    translate([0, 0, case_h + shell_preview_gap])
                        color(lid_color, lid_alpha) lid_preview_complete();
            }}
        }}
    }}

    // W1746B3P: CLEAR i BLACK holder podążają razem za częścią, w której są zamontowane.
    // BODY/dolna połówka pozostaje w układzie bazowym, a wkładki LID/górnej
    // połówki dostają dokładnie ten sam transform co sama pokrywa.
    if (scad_preview_show_lightpipe) {{
        lightpipe_alpha = scad_preview_style == "Półprzezroczysty" ? 0.58 : 0.82;
        if (scad_preview_show_body)
            lightpipe_body_preview(lightpipe_alpha);
        if (scad_preview_show_lid) {{
            if (shell_two_halves) {{
                if (scad_preview_layout == "Obok siebie") {{
                    if (scad_preview_lid_orientation == "Wnętrzem do góry")
                        translate([case_w + shell_preview_gap, 0, shell_upper_h]) rotate([180,0,0])
                            lightpipe_lid_preview(lightpipe_alpha);
                    else
                        translate([case_w + shell_preview_gap, 0, 0])
                            lightpipe_lid_preview(lightpipe_alpha);
                }} else if (scad_preview_layout == "Złożone — bez szczeliny") {{
                    translate([0,0,shell_split_z])
                        lightpipe_lid_preview(lightpipe_alpha);
                }} else {{
                    if (scad_preview_lid_orientation == "Wnętrzem do góry")
                        translate([0,0,shell_split_z + shell_preview_gap + shell_upper_h]) rotate([180,0,0])
                            lightpipe_lid_preview(lightpipe_alpha);
                    else
                        translate([0,0,shell_split_z + shell_preview_gap])
                            lightpipe_lid_preview(lightpipe_alpha);
                }}
            }} else {{
                if (scad_preview_layout == "Obok siebie") {{
                    if (scad_preview_lid_orientation == "Wnętrzem do góry")
                        translate([case_w + shell_preview_gap, 0, lid_th]) rotate([180,0,0])
                            lightpipe_lid_preview(lightpipe_alpha);
                    else
                        translate([case_w + shell_preview_gap, 0, 0])
                            lightpipe_lid_preview(lightpipe_alpha);
                }} else if (scad_preview_layout == "Złożone — bez szczeliny") {{
                    translate([0,0,case_h])
                        lightpipe_lid_preview(lightpipe_alpha);
                }} else {{
                    if (scad_preview_lid_orientation == "Wnętrzem do góry")
                        translate([0,0,case_h + shell_preview_gap + lid_th]) rotate([180,0,0])
                            lightpipe_lid_preview(lightpipe_alpha);
                    else
                        translate([0,0,case_h + shell_preview_gap])
                            lightpipe_lid_preview(lightpipe_alpha);
                }}
            }}
        }}
    }}

    if (scad_preview_show_pcb)
        pcb_board_preview();

    // FIX270W: panele mogą być pokazane w rzeczywistym położeniu montażowym, osobno albo w obu wariantach.
    panel_preview_alpha = scad_preview_style == "Półprzezroczysty" ? 0.72 : 1.0;
    panel_front_y = -case_l / 2 + panel_th / 2;
    panel_back_y  =  case_l / 2 - panel_th / 2;

    if (scad_preview_show_panels && (scad_preview_panels_mode == "Osadzone w obudowie" || scad_preview_panels_mode == "Osadzone i osobno")) {{
        if (front_panel_enabled && !front_panel_integrated)
            color("gold", panel_preview_alpha)
                translate([front_panel_x, panel_front_y, front_panel_z]) panel_front();
        if (back_panel_enabled && !back_panel_integrated)
            color("palegreen", panel_preview_alpha)
                translate([back_panel_x, panel_back_y, back_panel_z]) panel_back();
    }}

    if (scad_preview_show_panels && (scad_preview_panels_mode == "Pokazane osobno" || scad_preview_panels_mode == "Osadzone i osobno")) {{
        if (front_panel_enabled && !front_panel_integrated)
            color("gold", panel_preview_alpha)
                translate([helper_x, -max(front_panel_h, back_panel_h), 0]) panel_front();
        if (back_panel_enabled && !back_panel_integrated)
            color("palegreen", panel_preview_alpha)
                translate([helper_x,  max(front_panel_h, back_panel_h), 0]) panel_back();
    }}

    if (scad_preview_show_display_clamp && lid_display_enabled && !tilting_tft_lid_enabled && lid_display_clamp_enabled)
        translate([helper_x, -case_l / 2 - lid_display_clamp_h - 14, 0])
            lid_display_clamp();

    if (lid_display_enabled && !tilting_tft_lid_enabled && lid_display_bezel_enabled)
        translate([helper_x, case_l / 2 + lid_display_bezel_outer_h + 14, 0])
            color("orange") lid_display_bezel();

    if (scad_preview_show_battery_cover && battery_lipo_enabled && battery_lipo_hatch_enabled) {{
        hatch_cut_l = max(battery_lipo_l + 2 * battery_lipo_hatch_margin, 4);
        hatch_screw_d = max(battery_lipo_hatch_screw_d, 1.0);
        hatch_head_d = battery_lipo_hatch_screw_enabled ? max(hatch_screw_d * 2.0, 4.2) : 0;
        hatch_end_extension = battery_lipo_hatch_screw_enabled ? hatch_head_d / 2 + 1.0 : 1.5;
        hatch_cover_l = hatch_cut_l + 2 * hatch_end_extension;
        translate([0, -case_l / 2 - hatch_cover_l / 2 - 24, 0])
            battery_bottom_cover();
    }}
}}"""

def generate_rectangular_scad(params, export_mode="assembly", *, context=None):
    context = _require_context(context)
    params = prepare_geometry_params(params, shape="rectangular")
    # Z111 — ten sam zatwierdzony half_upper TEST3 musi być używany także przez
    # główny tor Assembly. Z110 przechwytywał tylko lid/half_upper, więc główny
    # obudowa_v02.scad nadal wywoływał stary proceduralny half_upper_preview_complete().
    approved_test3_source_z111 = context.resource_path(
        "reference_geometry", "TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl"
    )
    _z111_skip_assembly = bool(params.get("_z111_skip_approved_assembly", False)) if isinstance(params, dict) else False
    if (
        export_mode == "assembly"
        and not _z111_skip_assembly
        and context.approved_half_upper_available(params)
        and Path(approved_test3_source_z111).is_file()
    ):
        base_params = dict(params)
        base_params["_z111_skip_approved_assembly"] = True
        base_params["scad_preview_show_lid"] = False
        base_scad = generate_rectangular_scad(base_params, "assembly", context=context)
        approved_scad = str(approved_test3_source_z111).replace("\\", "/").replace(chr(34), '\\"')
        ref_cx = context.approved_reference_center_x
        ref_cy = context.approved_reference_center_y
        show_lid_scad = "true" if bool(params.get("scad_preview_show_lid", True)) else "false"
        addon = f"""

// Z111 — USER APPROVED TEST3 half_upper także w głównym Assembly.
module z111_approved_test3_half_upper() {{
    translate([{-ref_cx:.9f}, {-ref_cy:.9f}, 0])
        import(\"{approved_scad}\", convexity=20);
}}
if ({show_lid_scad}) {{
    if (scad_preview_layout == \"Obok siebie\") {{
        if (scad_preview_lid_orientation == \"Wnętrzem do góry\")
            translate([case_w + shell_preview_gap, 0, shell_upper_h])
                rotate([180, 0, 0]) z111_approved_test3_half_upper();
        else
            translate([case_w + shell_preview_gap, 0, 0])
                z111_approved_test3_half_upper();
    }} else if (scad_preview_layout == \"Złożone — bez szczeliny\") {{
        translate([0, 0, shell_split_z]) z111_approved_test3_half_upper();
    }} else {{
        if (scad_preview_lid_orientation == \"Wnętrzem do góry\")
            translate([0, 0, shell_split_z + shell_preview_gap + shell_upper_h])
                rotate([180, 0, 0]) z111_approved_test3_half_upper();
        else
            translate([0, 0, shell_split_z + shell_preview_gap])
                z111_approved_test3_half_upper();
    }}
}}
"""
        return base_scad + addon

    # Z110/Z114 — użytkownik zatwierdził fizyczny half_upper TEST3 jako wzorzec
    # druku. Dla zablokowanego wariantu obudowy/TFT korzystamy z tej bryły 1:1.
    # Edytowalne wartości wnęki 0° i USB-C nie mogą kierować bieżącego TEST3 do
    # wadliwego generatora proceduralnego; zmianę wariantu rozpoznają wymiary
    # obudowy oraz widocznego modułu/okna TFT.
    approved_test3_source = context.resource_path(
        "reference_geometry", "TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl"
    )
    use_approved_test3 = (
        export_mode in {"lid", "half_upper", "lid_tilting_preview"}
        and context.approved_half_upper_available(params)
        and Path(approved_test3_source).is_file()
    )
    if use_approved_test3:
        approved_scad = str(approved_test3_source).replace("\\", "/").replace('"', '\\"')
        if export_mode == "lid_tilting_preview":
            # Mini3D dokleja zatwierdzony LID bez booleanów po renderze klapki,
            # analogicznie do SAFE Z46. Produkcyjny STL pozostaje 1:1 wzorcem.
            roof_top_local = float(params.get("shell_upper_h", params.get("lid_th", 2.4)) or 2.4)
            lid_th_local = float(params.get("shell_upper_top_th", params.get("lid_th", 2.4)) or 2.4)
            tilting_preview_scad = make_tilting_display_print_scad(params)
            return (
                "// Z110 — approved TEST3 mesh merge after OpenSCAD; render moving TFT flap only\n"
                f"lid_th = {lid_th_local:.5f};\n"
                + tilting_preview_scad
                + f"\ntilting_tft_flap_preview_on_lid({roof_top_local:.5f}, tilting_display_angle);\n"
            )
        return (
            "// Z110 — USER APPROVED TEST3 half_upper; exact print geometry 1:1\n"
            f'import("{approved_scad}", convexity=20);\n'
        )
    # A50H15Z20: dla zweryfikowanego projektu TEST3 eksport produkcyjnego LID
    # korzysta z dokładnej bryły wyodrębnionej z Projekt3a.stl. Omija to długi
    # historyczny łańcuch union/difference, który tworzył kliny i przebicia BACK.
    # Ścieżka jest wyliczana względem instalacji programu, więc działa również
    # po rozpakowaniu pełnego kodu w innym katalogu.
    # A50H15Z46/Z76: kalibrowany rdzeń Z46 zachowuje pełną wnękę USB-C,
    # mechanikę TFT/osi i gniazda RIDGE 0.65 mm. Dla większych W/L Z76 nie
    # rozciąga rdzenia: helper rozsuwа wyłącznie zewnętrzne pasy pokrywy.
    # Przy niestandardowej geometrii rdzenia wracamy do generatora parametrycznego.
    reference_source = context.resource_path("reference_geometry", "OBUDOWA_Z46_USB_POCKET_RESTORED_SOCKET065.stl")
    reference = (
        context.prepare_reference_for_params(params, reference_source)
        if export_mode in {"lid", "half_upper", "lid_tilting_preview"}
        and not bool(params.get("z47_parametric_tft_pocket_enabled", False))
        else None
    )
    if reference is not None:
        # Z76: dla większego BODY nie przechodzimy już na niedokalibrowany
        # proceduralny zawias. SAFE Z46 może dostać nowe W/L przez piecewise
        # warp WYŁĄCZNIE zewnętrznych pasów; rdzeń TFT/USB-C pozostaje 1:1.
        reference_scad = str(reference).replace("\\", "/").replace('"', '\\"')
        if export_mode == "lid_tilting_preview":
            # Z55: produkcyjny Z46 pozostaje BIT-W-BIT nietknięty. W Mini3D
            # importujemy go w lokalnym układzie CaseLab, ALE dokładamy również
            # ruchomą klapkę TFT. Z54 kończył tutaj funkcję po samym imporcie Z46,
            # więc przy wyłączonym edytorze parametrycznym klapka znikała.
            z46_cx = 193.04853057861328
            z46_cy = 129.08528900146484
            roof_top_local = float(params.get("shell_upper_h", params.get("lid_th", 2.4)) or 2.4)
            lid_th_local = float(params.get("shell_upper_top_th", params.get("lid_th", 2.4)) or 2.4)
            tilting_preview_scad = make_tilting_display_print_scad(params)
            # Z56: NIE importujemy Z46 do tego samego przebiegu OpenSCAD co klapkę.
            # Z46 jest poprawnym wzorcem produkcyjnym, ale jego siatka nie jest zamknięta
            # dla operacji CGAL. Przy dwóch top-level meshach OpenSCAD próbował robić union,
            # odrzucał import Z46 i wynik Mini3D zawierał tylko ruchomą klapkę.
            # Renderujemy więc tutaj WYŁĄCZNIE klapkę. desktop_web_viewer.py po renderze
            # dokleja trójkąty wzorcowego Z46 bez booleanów, 1:1 dla podglądu.
            return (
                "// Z56 — SAFE Z46 mesh merge after OpenSCAD; render moving TFT flap only\n"
                f"lid_th = {lid_th_local:.5f};\n"
                + tilting_preview_scad
                + f"\ntilting_tft_flap_preview_on_lid({roof_top_local:.5f}, tilting_display_angle);\n"
            )
        return (
            "// A50H15Z46 — USB-C pocket and wire channel restored; RIDGE sockets 0.65\n"
            f'import("{reference_scad}", convexity=20);\n'
        )
    """
    Generuje kod OpenSCAD.

    export_mode:
    - assembly: obudowa i pokrywa obok siebie
    - body: tylko dolna część
    - lid: tylko pokrywa
    - panel_front: osobny panel przedni
    - panel_back: osobny panel tylny
    - display_clamp: osobna dolna osłona / ramka dociskowa wyświetlacza
    - display_bezel: osobna wciskana ramka wyświetlacza osadzana w otworze LID
    - battery_cover: osobna klapka/zaślepka od spodu dla LiPo
    """

    # W1740B: generator produkcyjny pracuje na własnej migawce.
    # Dzięki temu odbudowa pól pochodnych SCAD nie modyfikuje danych GUI.
    params = dict(params or {})

    # Z107: proceduralny fallback USB-C jest efektywną cechą geometrii,
    # nie zapisywanym stanem checkboxa. TEST3 może nadal przechowywać
    # lid_inside_usb_pocket_enabled=False, a gdy SAFE Z46 jest niedostępny,
    # lokalna migawka SCAD włącza wnękę wyłącznie na czas generowania.
    if context.usb_pocket_fallback_required(params):
        params["lid_inside_usb_pocket_enabled"] = True

    if "wall" in params:
        for key in ["wall_front", "wall_back", "wall_left", "wall_right"]:
            params.setdefault(key, params["wall"])

    # FIX254K: technologiczne dogłębienie wpustu panelu, żeby panel po druku nie wystawał.
    params.setdefault("panel_recess_sink_extra", 0.15)
    # FIX255A: wciskane wypustki paneli. Pozycje są liczone tylko w ramce body,
    # czyli tam, gdzie nie ma przelotowego wycięcia pod panel/złącze.
    params.setdefault("panel_press_tab_count", 4)
    params.setdefault("panel_press_tab_w", 2.4)
    params.setdefault("panel_press_tab_h", 2.4)
    params.setdefault("panel_press_tab_depth", 1.2)
    params.setdefault("panel_press_tab_clearance", 0.25)

    # W1746B: serwisowe zatrzaski wspornikowe LEFT/RIGHT dla dwóch poziomych połówek.
    params.setdefault("shell_cantilever_enabled", False)
    params.setdefault("shell_cantilever_outward", True)
    params.setdefault("shell_cantilever_old_body_compat", False)
    params.setdefault("shell_cantilever_w", 6.5)
    params.setdefault("shell_cantilever_t", 1.2)
    params.setdefault("shell_cantilever_len", 13.0)
    params.setdefault("shell_cantilever_hook", 0.8)
    params.setdefault("shell_cantilever_hook_h", 1.25)
    params.setdefault("shell_cantilever_clearance", 0.18)
    params.setdefault("shell_cantilever_anchor", 2.1)
    params.setdefault("shell_cantilever_keepout", 1.0)
    params.setdefault("shell_cantilever_left_1_enabled", True)
    params.setdefault("shell_cantilever_left_2_enabled", True)
    params.setdefault("shell_cantilever_right_1_enabled", True)
    params.setdefault("shell_cantilever_right_2_enabled", True)
    params.setdefault("shell_cantilever_left_y1", -20.0)
    params.setdefault("shell_cantilever_left_y2", 20.0)
    params.setdefault("shell_cantilever_right_y1", -20.0)
    params.setdefault("shell_cantilever_right_y2", 20.0)

    # FIX107: zgodność ze starszymi projektami/testami bez osobnych parametrów słupków.
    params.setdefault("body_post_d", params.get("post_d", 7.0))
    params.setdefault("body_post_h", params.get("post_h", 10.0))
    params.setdefault("body_post_hole_d", params.get("screw_hole_d", 2.8))
    params.setdefault("body_post_mode", "normalne z otworem")
    for post_key in ["fl", "fr", "bl", "br"]:
        params.setdefault(f"post_{post_key}_mode", params.get("body_post_mode", "normalne z otworem"))
    params.setdefault("body_post_slot_w", 8.0)
    params.setdefault("body_post_slot_h", 2.0)
    # FIX250N: domyślna głębokość szczeliny nie jest już wartością „na sztywno”;
    # kreator dla wsuwanej PCB liczy ją automatycznie od średnicy słupka.
    params.setdefault("body_post_slot_depth", 4.2)
    params.setdefault("body_post_slot_wall", 1.6)
    params.setdefault("pcb_clip_clearance", 0.3)
    params.setdefault("pcb_clip_lip_len", 2.4)
    params.setdefault("pcb_clip_lip_th", 1.2)
    params.setdefault("pcb_clip_lip_w", 5.0)
    params.setdefault("internal_dividers_enabled", False)
    params.setdefault("internal_divider_show_cell_labels", True)
    params.setdefault("internal_dividers_x", 0)
    params.setdefault("internal_dividers_y", 0)
    params.setdefault("internal_divider_th", 1.6)
    params.setdefault("internal_divider_h", 15.0)
    params.setdefault("internal_divider_floor", 0.0)
    params.setdefault("internal_divider_margin", 2.0)
    params.setdefault("pcb_board_enabled", False)
    params.setdefault("pcb_board_locked", False)
    params.setdefault("pcb_image_enabled", False)
    params.setdefault("pcb_image_path", "")
    params.setdefault("pcb_image_fit_mode", "Dopasuj do obrysu PCB")
    params.setdefault("pcb_image_scale", 100.0)
    params.setdefault("pcb_image_offset_x", 0.0)
    params.setdefault("pcb_image_offset_y", 0.0)
    params.setdefault("pcb_image_rotation", 0)
    params.setdefault("pcb_image_opacity", 70.0)
    params.setdefault("pcb_image_auto_crop", True)
    params.setdefault("pcb_image_manual_crop_enabled", False)
    params.setdefault("pcb_image_manual_crop", [])
    params.setdefault("pcb_board_x", 0.0)
    params.setdefault("pcb_board_y", 0.0)
    params.setdefault("pcb_board_w", 50.0)
    params.setdefault("pcb_board_l", 80.0)
    params.setdefault("pcb_board_z", params.get("body_post_h", params.get("post_h", 10.0)))
    params.setdefault("pcb_board_th", 1.6)
    # FIX270A: dokładny stos PCB. PCB Z oznacza spód laminatu; elementy dolne
    # schodzą poniżej PCB Z, a elementy górne zaczynają się nad laminatem.
    params.setdefault("pcb_components_bottom_h", 0.0)
    params.setdefault("pcb_components_top_h", 0.0)
    # FIX262: pomocnicza strefa wysokości elementów nad PCB w OpenSCAD.
    params.setdefault("pcb_zone_top_enabled", True)
    params.setdefault("pcb_zone_top_h", 10.0)
    params.setdefault("pcb_zone_top_margin", 1.0)
    # W1746B2: osobny, dokładny luz 3D między języczkiem zatrzasku i PCB.
    params.setdefault("shell_cantilever_pcb_clearance", 0.30)
    # FIX256A: rezerwacja miejsca na płaski pakiet LiPo pod PCB.
    # To jest objętość pomocnicza/audytowa, nie dodajemy tu drukowanego "akumulatora" do body STL.
    params.setdefault("battery_lipo_enabled", False)
    params.setdefault("battery_lipo_x", 0.0)
    params.setdefault("battery_lipo_y", 0.0)
    params.setdefault("battery_lipo_w", 35.0)
    params.setdefault("battery_lipo_l", 50.0)
    params.setdefault("battery_lipo_h", 6.0)
    params.setdefault("battery_lipo_clearance", 0.8)
    params.setdefault("battery_lipo_auto_raise_pcb", True)
    # FIX258A: drukowany niski uchwyt/ramka trzymająca LiPo na dnie body.
    params.setdefault("battery_lipo_tray_enabled", True)
    params.setdefault("battery_lipo_tray_wall", 1.2)
    params.setdefault("battery_lipo_tray_h", 1.2)
    params.setdefault("battery_lipo_tray_gap", 0.6)
    params.setdefault("battery_lipo_tray_end_stops", True)
    # FIX258B: kanał/wyjście przewodów z ramki LiPo.
    params.setdefault("battery_lipo_wire_channel", False)
    params.setdefault("battery_lipo_wire_channel_w", 6.0)
    params.setdefault("battery_lipo_wire_channel_l", 12.0)
    params.setdefault("battery_lipo_wire_channel_side", "BACK")
    # FIX258C: opcjonalne górne łapki przytrzymujące LiPo za krawędzie.
    params.setdefault("battery_lipo_top_clips_enabled", False)
    params.setdefault("battery_lipo_top_clip_w", 6.0)
    params.setdefault("battery_lipo_top_clip_d", 4.0)
    params.setdefault("battery_lipo_top_clip_th", 0.8)
    params.setdefault("battery_lipo_top_clip_z_gap", 0.4)
    # FIX259A: opcjonalna dolna klapka serwisowa/zaślepka pod LiPo.
    params.setdefault("battery_lipo_hatch_enabled", False)
    params.setdefault("battery_lipo_hatch_margin", 3.0)
    params.setdefault("battery_lipo_hatch_cover_th", 1.0)
    params.setdefault("battery_lipo_hatch_lip_h", 0.0)
    params.setdefault("battery_lipo_hatch_lip_gap", 0.25)
    params.setdefault("battery_lipo_hatch_screw_enabled", True)
    params.setdefault("battery_lipo_hatch_screw_d", 2.2)
    # FIX259B: alternatywna wnęka/kieszeń LiPo z otworami na przewody.
    params.setdefault("battery_lipo_pocket_enabled", False)
    params.setdefault("battery_lipo_pocket_wall", 3.0)
    params.setdefault("battery_lipo_pocket_h", 8.0)
    params.setdefault("battery_lipo_pocket_gap", 0.6)
    params.setdefault("battery_lipo_pocket_wire_holes", False)
    params.setdefault("battery_lipo_pocket_wire_hole_d", 2.2)
    params.setdefault("battery_lipo_pocket_wire_hole_spacing", 6.0)
    params.setdefault("battery_lipo_pocket_wire_hole_side", "LEFT")
    # FIX269Y: opcjonalna cienka membrana technologiczna zamykająca otwór wnęki podczas druku.
    params.setdefault("battery_lipo_print_membrane_enabled", False)
    params.setdefault("battery_lipo_print_membrane_th", 0.2)
    params.setdefault("lid_post_d", params.get("post_d", 7.0))
    params.setdefault("lid_post_h", min(params.get("post_h", 10.0), 6.0))
    params.setdefault("lid_post_hole_d", params.get("screw_hole_d", 2.8))
    # FIX271R: każdy słupek LID i każdy otwór LID ma własne X/Y.
    # Dla starszych projektów pozycje są dziedziczone z odpowiadających słupków BODY.
    _lid_corner_defaults = {
        "fl": (params.get("post_fl_x", 0.0), params.get("post_fl_y", 0.0)),
        "fr": (params.get("post_fr_x", 0.0), params.get("post_fr_y", 0.0)),
        "bl": (params.get("post_bl_x", 0.0), params.get("post_bl_y", 0.0)),
        "br": (params.get("post_br_x", 0.0), params.get("post_br_y", 0.0)),
    }
    for _cid, (_cx, _cy) in _lid_corner_defaults.items():
        params.setdefault(f"lid_post_{_cid}_x", _cx)
        params.setdefault(f"lid_post_{_cid}_y", _cy)
        params.setdefault(f"lid_hole_{_cid}_x", _cx)
        params.setdefault(f"lid_hole_{_cid}_y", _cy)
    params.setdefault("lid_display_clamp_mode", "ramka")
    # FIX278M: osobna ozdobna ramka wciskana w otwór wyświetlacza LID.
    params.setdefault("lid_display_bezel_enabled", False)
    params.setdefault("lid_display_bezel_follow_window", True)
    params.setdefault("lid_display_bezel_x", params.get("lid_display_x", 0.0))
    params.setdefault("lid_display_bezel_y", params.get("lid_display_y", 0.0))
    params.setdefault("lid_display_bezel_outer_w", float(params.get("lid_display_window_w", 28.0)) + 8.0)
    params.setdefault("lid_display_bezel_outer_h", float(params.get("lid_display_window_h", 14.0)) + 8.0)
    params.setdefault("lid_display_bezel_window_w", float(params.get("lid_display_window_w", 28.0)) + 0.4)
    params.setdefault("lid_display_bezel_window_h", float(params.get("lid_display_window_h", 14.0)) + 0.4)
    params.setdefault("lid_display_bezel_th", 1.6)
    params.setdefault("lid_display_bezel_corner_r", 2.0)
    params.setdefault("lid_display_bezel_rim_enabled", True)
    params.setdefault("lid_display_bezel_rim_w", 1.2)
    params.setdefault("lid_display_bezel_rim_h", 0.8)
    params.setdefault("lid_display_bezel_fit_clearance", 0.2)
    params.setdefault("lid_display_bezel_insert_depth", 2.4)
    params.setdefault("lid_display_bezel_insert_wall", 0.8)
    params.setdefault("lid_display_bezel_lock_enabled", False)
    params.setdefault("lid_display_bezel_lock_size", 0.25)
    params.setdefault("lid_display_bezel_lock_h", 0.6)
    params.setdefault("lid_display_bezel_lock_inside_shift", 0.0)
    params.setdefault("lid_display_bezel_fit_test_length", 28.0)
    # FIX271O: okno, ramka/kieszeń i słupki wyświetlacza mają niezależne środki.
    # Starsze projekty zachowują dotychczasowe położenie wszystkich elementów.
    params.setdefault("lid_display_frame_x", params.get("lid_display_x", 0.0))
    params.setdefault("lid_display_frame_y", params.get("lid_display_y", 0.0))
    params.setdefault("lid_display_posts_x", params.get("lid_display_x", 0.0))
    params.setdefault("lid_display_posts_y", params.get("lid_display_y", 0.0))
    params.setdefault("front_panel_near_pcb", False)
    params.setdefault("back_panel_near_pcb", False)
    params.setdefault("front_panel_center_relief_w", max(float(params.get("pcb_board_w", 50.0)) + 4.0, 20.0))
    params.setdefault("back_panel_center_relief_w", max(float(params.get("pcb_board_w", 50.0)) + 4.0, 20.0))
    for optional_flag in [
        "lid_display_enabled",
        "lid_display_window_enabled",
        "lid_display_posts_enabled",
        "lid_display_clamp_enabled",
        "lid_display_bezel_enabled",
        "lid_display_bezel_follow_window",
        "lid_display_bezel_lock_enabled",
        "lid_display_frame_enabled",
        "lid_display_screw_holes_enabled",
    ]:
        params.setdefault(optional_flag, False)

    (
        holes_json_comment,
        lightpipe_modules_scad,
        tilting_display_modules_scad,
    ) = _prepare_rectangular_feature_scad(params)

    scad = (
        _render_rectangular_common_scad(params, export_mode, holes_json_comment)
        + _render_rectangular_body_scad(params)
        + _render_rectangular_lid_scad(params)
        + _render_rectangular_halves_scad(
            params,
            lightpipe_modules_scad,
            tilting_display_modules_scad,
        )
        + _render_rectangular_export_scad()
    )
    return textwrap.dedent(scad).strip() + "\n"




