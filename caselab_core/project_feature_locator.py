"""W600: heurystyczne przypisywanie problemów siatki do elementów projektu.

Moduł nie modyfikuje geometrii. Buduje proste strefy przestrzenne na podstawie
parametrów projektu i wskazuje najbliższy element dla klastra diagnostycznego.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import sqrt
from typing import Any, Iterable, Mapping


@dataclass(frozen=True)
class FeatureZone:
    feature_id: str
    label: str
    kind: str
    bounds: tuple[float, float, float, float, float, float]
    cause_hint: str
    priority: int = 50


def _f(params: Mapping[str, Any], key: str, default: float = 0.0) -> float:
    try:
        return float(params.get(key, default) or default)
    except Exception:
        return float(default)


def _b(params: Mapping[str, Any], key: str, default: bool = False) -> bool:
    return bool(params.get(key, default))


def _box(cx: float, cy: float, cz: float, sx: float, sy: float, sz: float, margin: float = 0.0):
    return (cx-sx/2-margin, cx+sx/2+margin,
            cy-sy/2-margin, cy+sy/2+margin,
            cz-sz/2-margin, cz+sz/2+margin)


def _distance_to_box(point, bounds) -> float:
    x,y,z = (float(v) for v in point)
    x1,x2,y1,y2,z1,z2 = bounds
    dx = max(x1-x, 0.0, x-x2)
    dy = max(y1-y, 0.0, y-y2)
    dz = max(z1-z, 0.0, z-z2)
    return sqrt(dx*dx + dy*dy + dz*dz)


def _wall_zone(label, kind, cx, cy, cz, sx, sy, sz, hint, priority=80):
    return FeatureZone(kind.lower(), label, kind, _box(cx,cy,cz,sx,sy,sz,0.8), hint, priority)


def build_feature_zones(params: Mapping[str, Any], mode: str = "") -> list[FeatureZone]:
    p=params
    zones: list[FeatureZone]=[]
    w,l,h=_f(p,"case_w",80),_f(p,"case_l",100),_f(p,"case_h",30)
    wf,wb=_f(p,"wall_front",_f(p,"wall",2)),_f(p,"wall_back",_f(p,"wall",2))
    wl,wr=_f(p,"wall_left",_f(p,"wall",2)),_f(p,"wall_right",_f(p,"wall",2))
    bottom,lid_th=_f(p,"bottom",2),_f(p,"lid_th",2)
    mode_l=str(mode or "").lower()

    # Główne powierzchnie obudowy — niski priorytet, aby elementy szczegółowe wygrywały.
    zones += [
        _wall_zone("ściana FRONT","wall_front",0,-l/2+wf/2,h/2,w,wf,h,"Sprawdź operacje boolean otworów, panelu i prowadnic na ścianie FRONT."),
        _wall_zone("ściana BACK","wall_back",0,l/2-wb/2,h/2,w,wb,h,"Sprawdź operacje boolean otworów, panelu i prowadnic na ścianie BACK."),
        _wall_zone("ściana LEFT","wall_left",-w/2+wl/2,0,h/2,wl,l,h,"Sprawdź połączenie ściany LEFT z zatrzaskiem, otworem lub elementem wewnętrznym."),
        _wall_zone("ściana RIGHT","wall_right",w/2-wr/2,0,h/2,wr,l,h,"Sprawdź połączenie ściany RIGHT z zatrzaskiem, otworem lub elementem wewnętrznym."),
        FeatureZone("floor","dno BODY","floor",_box(0,0,bottom/2,w,l,bottom,0.8),"Sprawdź połączenie dna z wnęką, słupkiem lub przegrodą.",70),
        FeatureZone("lid_roof","dach LID","lid_roof",_box(0,0,h-lid_th/2,w,l,lid_th,0.8),"Sprawdź okno, napis, słupek lub kieszeń wykonane w dachu LID.",70),
    ]

    if _b(p,"shell_two_halves",False) or "half" in str(p.get("shell_construction_mode","")).lower() or "połów" in str(p.get("shell_construction_mode","")).lower():
        split=_f(p,"shell_split_z",h*0.6)
        zones.append(FeatureZone("split_joint","linia podziału BODY/LID","split_joint",_box(0,0,split,w,l,1.2,1.2),"Sprawdź pióro/rowek, luz i współpłaszczyznowe połączenia na linii podziału.",20))
        if _b(p,"shell_snap_enabled",True):
            d=max(_f(p,"shell_snap_d",1.6),1.0); z=split
            # przybliżone strefy czterech boków; dokładna liczba nie jest potrzebna do diagnozy.
            for side,cx,cy,sx,sy in (("LEFT",-w/2,0,d,l*0.55),("RIGHT",w/2,0,d,l*0.55),("FRONT",0,-l/2,w*0.55,d),("BACK",0,l/2,w*0.55,d)):
                enabled = _b(p,"shell_snap_lr",True) if side in ("LEFT","RIGHT") else _b(p,"shell_snap_fb",False)
                if enabled:
                    zones.append(FeatureZone(f"shell_snap_{side.lower()}",f"zatrzaski boczne {side}","shell_snap",_box(cx,cy,z,sx,sy,d*2.8,1.2),"Sprawdź przenikanie trzpienia zatrzasku, kieszeni i ściany na linii podziału.",10))

    # Panele, prowadnice i otwory panelowe.
    for side,cy in (("front",-l/2),("back",l/2)):
        if _b(p,f"{side}_panel_enabled",False):
            pw,ph=_f(p,f"{side}_panel_w",0),_f(p,f"{side}_panel_h",0)
            px,pz=_f(p,f"{side}_panel_x",0),_f(p,f"{side}_panel_z",h/2)
            th=max(_f(p,"panel_th",1.2),_f(p,f"{side}_slide_rail_d",1.6))
            label=side.upper()
            zones.append(FeatureZone(f"panel_{side}",f"panel {label}","panel",_box(px,cy,pz,pw,th*4,ph,1.2),"Sprawdź obrys panelu, wgłębienie oraz nakładanie wycięć panelowych.",12))
            zones.append(FeatureZone(f"panel_rails_{side}",f"prowadnice panelu {label}","panel_rails",_box(px,cy,pz,pw+8,th*6,ph+5,1.0),"Sprawdź prowadnice, kieszeń, belkę dolną i luz panelu.",16))

    # Otwory i złącza — mapowanie ścian na współrzędne modelu.
    for idx,hole in enumerate(p.get("holes",[]) or []):
        if not isinstance(hole,Mapping) or not hole.get("enabled",True): continue
        wall=str(hole.get("wall","front")).lower(); name=str(hole.get("name") or hole.get("type") or f"otwór {idx+1}")
        x=float(hole.get("x",0) or 0); y=float(hole.get("y",0) or 0); z=float(hole.get("z",h/2) or h/2)
        hw=max(float(hole.get("w",hole.get("d",4)) or 4),2.0); hh=max(float(hole.get("h",hole.get("d",4)) or 4),2.0)
        if "front" in wall: center=(x,-l/2,z); size=(hw,5.0,hh)
        elif "back" in wall: center=(x,l/2,z); size=(hw,5.0,hh)
        elif "left" in wall: center=(-w/2,y,z); size=(5.0,hw,hh)
        elif "right" in wall: center=(w/2,y,z); size=(5.0,hw,hh)
        elif "lid" in wall: center=(x,y,h); size=(hw,hh,5.0)
        else: continue
        zones.append(FeatureZone(f"hole_{idx}",f"otwór/złącze: {name}","hole",_box(*center,*size,1.5),"Sprawdź kształt otworu, promień narożników i jego przecięcie z krawędzią lub sąsiednim elementem.",5))

    # Słupki PCB/body.
    if _b(p,"body_posts",False):
        post_d=max(_f(p,"body_post_d",_f(p,"post_d",5)),2.0); post_h=max(_f(p,"body_post_h",_f(p,"post_h",8)),1.0)
        for code,name in (("fl","przedni lewy"),("fr","przedni prawy"),("bl","tylny lewy"),("br","tylny prawy")):
            if not _b(p,f"post_enabled_{code}",True): continue
            x,y=_f(p,f"post_{code}_x",0),_f(p,f"post_{code}_y",0)
            zones.append(FeatureZone(f"body_post_{code}",f"słupek PCB {name}","body_post",_box(x,y,bottom+post_h/2,post_d,post_d,post_h,1.2),"Sprawdź połączenie słupka z dnem, otwór śruby, klips lub tylną podporę.",8))

    # Wyświetlacz i jego słupki.
    if _b(p,"lid_display_enabled",False):
        x,y=_f(p,"lid_display_x",0),_f(p,"lid_display_y",0)
        ww,wh=_f(p,"lid_display_pocket_w",_f(p,"lid_display_window_w",40)),_f(p,"lid_display_pocket_h",_f(p,"lid_display_window_h",30))
        zones.append(FeatureZone("lid_display","okno i ramka wyświetlacza","display",_box(x,y,h,ww,wh,max(5,lid_th+3),1.5),"Sprawdź okno, kieszeń ramki i ich odległość od krawędzi LID.",7))
        if _b(p,"lid_display_posts_enabled",False):
            sx,sy=_f(p,"lid_display_screw_spacing_x",ww),_f(p,"lid_display_screw_spacing_y",wh)
            pd=max(_f(p,"lid_display_post_d",4.5),2); ph=max(_f(p,"lid_display_post_h",5),1)
            for ix,dx in enumerate((-sx/2,sx/2)):
                for iy,dy in enumerate((-sy/2,sy/2)):
                    zones.append(FeatureZone(f"display_post_{ix}_{iy}",f"słupek wyświetlacza {ix*2+iy+1}","display_post",_box(x+dx,y+dy,h-ph/2,pd,pd,ph,1.0),"Sprawdź połączenie słupka wyświetlacza z dachem i otwór śruby.",4))

    # LiPo: wnęka, klapka i uchwyty.
    if _b(p,"battery_lipo_enabled",False):
        x,y=_f(p,"battery_lipo_x",0),_f(p,"battery_lipo_y",0)
        bw,bl,bh=_f(p,"battery_lipo_w",35),_f(p,"battery_lipo_l",45),_f(p,"battery_lipo_h",6)
        wall=_f(p,"battery_lipo_pocket_wall",2); gap=_f(p,"battery_lipo_pocket_gap",.6)
        if _b(p,"battery_lipo_pocket_enabled",False) or _b(p,"battery_lipo_tray_enabled",False):
            zones.append(FeatureZone("lipo_pocket","wnęka/uchwyt LiPo","lipo_pocket",_box(x,y,bottom+bh/2,bw+2*(wall+gap),bl+2*(wall+gap),bh+4,1.2),"Sprawdź ścianki wnęki, klipsy, kanał przewodów i połączenie z dnem.",9))
        if _b(p,"battery_lipo_hatch_enabled",False):
            margin=_f(p,"battery_lipo_hatch_margin",3); th=_f(p,"battery_lipo_hatch_cover_th",1.2)
            zones.append(FeatureZone("lipo_hatch","klapka LiPo","lipo_hatch",_box(x,y,0,bw+2*margin,bl+2*margin,th+4,1.2),"Sprawdź obrys klapki, rant, membranę i gniazda śrub.",6))

    # Przegrody wewnętrzne.
    if _b(p,"internal_dividers_enabled",False):
        th=max(_f(p,"internal_divider_th",1.2),0.5); dh=max(_f(p,"internal_divider_h",10),1)
        for axis,key in (("X","internal_dividers_x"),("Y","internal_dividers_y")):
            raw=p.get(key,[]) or []
            if isinstance(raw,str):
                try: raw=[float(v.strip()) for v in raw.replace(';',',').split(',') if v.strip()]
                except Exception: raw=[]
            for i,val in enumerate(raw if isinstance(raw,(list,tuple)) else []):
                try: pos=float(val)
                except Exception: continue
                bounds=_box(pos,0,bottom+dh/2,th,l,dh,1.0) if axis=="X" else _box(0,pos,bottom+dh/2,w,th,dh,1.0)
                zones.append(FeatureZone(f"divider_{axis.lower()}_{i}",f"przegroda {axis} nr {i+1}","divider",bounds,"Sprawdź połączenie przegrody z dnem, ścianą lub sąsiednim elementem.",18))
    # W621: STL części są eksportowane w lokalnym układzie współrzędnych.
    # half_upper jest przesunięta do Z=0, natomiast strefy powyżej były budowane
    # w globalnym układzie całej obudowy. Bez tej korekty dach LID mógł zostać
    # błędnie opisany jako dno BODY.
    if mode_l in ("half_upper", "lid") and (_b(p,"shell_two_halves",False) or mode_l == "half_upper"):
        split=_f(p,"shell_split_z",h*0.6)
        local_h=max(0.1,h-split)
        allowed={"wall_front","wall_back","wall_left","wall_right","lid_roof","split_joint","shell_snap","display","display_post","hole","panel","panel_rails"}
        transformed=[]
        for zone in zones:
            if zone.kind not in allowed:
                continue
            x1,x2,y1,y2,z1,z2=zone.bounds
            z1-=split; z2-=split
            if z2 < -2.0 or z1 > local_h+2.0:
                continue
            transformed.append(FeatureZone(zone.feature_id,zone.label,zone.kind,(x1,x2,y1,y2,z1,z2),zone.cause_hint,zone.priority))
        zones=transformed
    elif mode_l in ("half_lower", "body") and _b(p,"shell_two_halves",False):
        split=_f(p,"shell_split_z",h*0.6)
        zones=[z for z in zones if z.bounds[4] <= split+2.0 and z.kind not in {"lid_roof","display","display_post"}]
    elif mode_l == "battery_cover":
        # Osobny STL klapki nie może być przypisywany do dna BODY ani ścian obudowy.
        zones=[z for z in zones if z.kind == "lipo_hatch"]
        if not zones:
            x,y=_f(p,"battery_lipo_x",0),_f(p,"battery_lipo_y",0)
            bw,bl=_f(p,"battery_lipo_w",35),_f(p,"battery_lipo_l",45)
            margin=_f(p,"battery_lipo_hatch_margin",3); th=_f(p,"battery_lipo_hatch_cover_th",1.2)
            zones=[FeatureZone("lipo_hatch","klapka LiPo","lipo_hatch",_box(x,y,th/2,bw+2*margin,bl+2*margin,max(th,0.2),1.2),"Sprawdź obrys klapki, rant, membranę i gniazda śrub.",1)]
    return zones


def locate_problem_feature(problem: Mapping[str, Any], params: Mapping[str, Any], mode: str = "") -> dict[str, Any]:
    center=problem.get("center",(0,0,0))
    zones=build_feature_zones(params,mode)
    if not zones:
        return {"feature_id":"","feature_label":"nieokreślony element","feature_kind":"unknown","distance_mm":None,"confidence":"niska","cause_hint":"Sprawdź wskazany obszar modelu i ostatnio zmieniane parametry."}
    ranked=sorted(((_distance_to_box(center,z.bounds),z.priority,z) for z in zones),key=lambda x:(x[0],x[1]))
    dist,_,zone=ranked[0]
    confidence="wysoka" if dist<=0.35 else "średnia" if dist<=2.0 else "niska"
    return {"feature_id":zone.feature_id,"feature_label":zone.label,"feature_kind":zone.kind,"distance_mm":round(dist,3),"confidence":confidence,"cause_hint":zone.cause_hint}


def annotate_problems(problems: Iterable[Mapping[str, Any]], params: Mapping[str, Any], mode: str = "") -> list[dict[str, Any]]:
    result=[]
    for problem in problems or []:
        item=dict(problem)
        item.update(locate_problem_feature(item,params,mode))
        result.append(item)
    return result
