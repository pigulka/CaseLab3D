"""Edytory modułów: wentylator, mocowania PCB, przełączniki, światłowody.

R9.12I: wydzielone z caselab_ui/tabs/hardware_tabs.py bez zmian logiki.
Funkcje z argumentem ``self`` instaluje w CaseLabApp
hardware_tabs.install_hardware_tab_methods.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)

from caselab_ui.tabs.hardware._common import (  # noqa: F401
    LIGHTPIPE_KIND,
    Path,
    filedialog,
    io_fs,
    lightpipe_opening_geometry,
    make_lightpipe_holder_scad,
    make_lightpipe_pair_scad,
    make_lightpipe_scad,
    messagebox,
    normalize_lightpipe_params,
    re,
    recess_depth_for_collar,
    resolve_lightpipe_params,
    resolve_round_switch_params,
    simpledialog,
    subprocess,
    tk,
    ttk,
    wall_thickness_for_lightpipe,
)
from caselab_ui.tabs.hardware.compound_groups import (  # noqa: F401
    _hardware_hole_transaction,
    _hardware_holes,
)

def _fan_preset_size(self, preset_name, preset=None):
    """FIX273T: rozpoznaje nominalny rozmiar modułu FAN z presetu."""
    import re
    m = re.search(r"(?:FAN|wentylatora|Wentylator)\s*(20|30|40|50)", str(preset_name or ""), re.I)
    if m:
        return int(m.group(1))
    try:
        if preset and preset.get("fan_size"):
            return int(preset.get("fan_size"))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return None

def _set_fan_mount_controls_from_preset(self, preset_name, preset):
    """FIX273T: ustawia edytowalne parametry modułu wentylatora."""
    size = self._fan_preset_size(preset_name, preset)
    if not size:
        return
    specs = {
        20: (16.0, 5.0, 2.2, 5.0),
        30: (24.0, 6.0, 3.0, 5.0),
        40: (32.0, 6.5, 3.2, 5.0),
        50: (40.0, 7.0, 3.2, 5.0),
    }
    spacing, post_d, hole_d, post_h = specs[size]
    for attr, value in [
        ("compound_screw_spacing", spacing),
        ("compound_screw_d", hole_d),
        ("fan_post_d_entry", post_d),
        ("fan_post_h_entry", post_h),
    ]:
        widget = getattr(self, attr, None)
        if widget is not None:
            try:
                widget.delete(0, "end")
                widget.insert(0, str(value))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if hasattr(self, "fan_mount_mode"):
        self.fan_mount_mode.set("Śruba przelotowa")
    if hasattr(self, "fan_support_ring_enabled"):
        self.fan_support_ring_enabled.set(True)
    for attr, value in (("fan_support_ring_w_entry", 1.5), ("fan_support_ring_h_entry", 2.0)):
        widget = getattr(self, attr, None)
        if widget is not None:
            try:
                widget.delete(0, "end")
                widget.insert(0, str(value))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if hasattr(self, "fan_air_duct_enabled"):
        self.fan_air_duct_enabled.set(False)
    flow_by_size = {20:17.0, 30:27.0, 40:36.0, 50:45.0}
    for attr, value in (
        ("fan_air_duct_length_entry", 10.0),
        ("fan_air_duct_end_d_entry", flow_by_size.get(size, 20.0)),
        ("fan_air_duct_wall_entry", 1.2),
        ("fan_air_duct_offset_a_entry", 0.0),
        ("fan_air_duct_offset_b_entry", 0.0),
    ):
        widget = getattr(self, attr, None)
        if widget is not None:
            try:
                widget.delete(0, "end"); widget.insert(0, str(value))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if hasattr(self, "fan_filter_enabled"):
        self.fan_filter_enabled.set(False)
    for attr, value in (
        ("fan_filter_frame_w_entry", 2.0),
        ("fan_filter_frame_h_entry", 2.0),
        ("fan_filter_seat_depth_entry", 0.6),
        ("fan_filter_clearance_entry", 0.3),
    ):
        widget = getattr(self, attr, None)
        if widget is not None:
            try:
                widget.delete(0, "end"); widget.insert(0, str(value))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _commit_hardware_hole_batch(self, *, updates=None, additions=None, removals=None, source="hardware_tabs"):
    return self.project_controller.apply_hole_batch(
        self, updates=updates or {}, additions=additions or [], removals=removals or [], source=source
    )

def edit_selected_fan_module(self):
    """FIX273T: edycja istniejącej grupy FAN bez ponownego dodawania presetu."""
    # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (edit selected fan module).")
        return
    if getattr(self, "project_edit_locked_var", None) is not None and self.project_edit_locked_var.get():
        messagebox.showwarning("Projekt zablokowany", "Najpierw odblokuj projekt.")
        return
    idx = getattr(self, "editing_hole_index", None)
    if idx is None or not (0 <= idx < len(self.holes)):
        messagebox.showinfo("Moduł FAN", "Zaznacz dowolny słupek albo osłonę należącą do zestawu wentylatora.")
        return
    group_id = str(self.holes[idx].get("group_id") or "")
    members = [i for i,h in enumerate(self.holes) if group_id and str(h.get("group_id") or "") == group_id]
    posts = [i for i in members if str(self.holes[i].get("group_role") or "").startswith("post_")]
    if len(posts) != 4:
        messagebox.showinfo("Moduł FAN", "Zaznacz element kompletnego zestawu FAN zawierającego cztery słupki.")
        return
    sample = self.holes[posts[0]]
    wall = str(sample.get("wall", "front_inside"))
    if wall in ["front", "back", "front_inside", "back_inside", "panel_front", "panel_back"]:
        akey, bkey = "x", "z"
    elif wall in ["left", "right", "left_inside", "right_inside"]:
        akey, bkey = "y", "z"
    else:
        akey, bkey = "x", "y"
    avals=[float(self.holes[i].get(akey,0)) for i in posts]
    bvals=[float(self.holes[i].get(bkey,0)) for i in posts]
    spacing0=max(max(avals)-min(avals), max(bvals)-min(bvals))
    post_d0=float(sample.get("w",5))
    hole_d0=float(sample.get("radius",1.1))*2
    post_h0=float(sample.get("depth",5))
    mode0=str(sample.get("fan_mount_mode") or "Śruba przelotowa")
    spacing=simpledialog.askfloat("Moduł FAN", "Rozstaw osi słupków [mm]:", initialvalue=spacing0, minvalue=1.0, parent=self)
    if spacing is None: return
    post_d=simpledialog.askfloat("Moduł FAN", "Średnica zewnętrzna słupka [mm]:", initialvalue=post_d0, minvalue=1.0, parent=self)
    if post_d is None: return
    hole_d=simpledialog.askfloat("Moduł FAN", "Średnica otworu / gniazda [mm]:", initialvalue=hole_d0, minvalue=0.4, parent=self)
    if hole_d is None: return
    post_h=simpledialog.askfloat("Moduł FAN", "Wysokość słupka [mm]:", initialvalue=post_h0, minvalue=0.3, parent=self)
    if post_h is None: return
    mode=simpledialog.askstring("Moduł FAN", "Tryb: przelot / wkręt / insert", initialvalue={"Śruba przelotowa":"przelot","Wkręt w plastik":"wkręt","Insert termiczny":"insert"}.get(mode0,"przelot"), parent=self)
    if mode is None: return
    ring_members = [i for i in members if str(self.holes[i].get("group_role") or "") == "support_ring"]
    ring_enabled = messagebox.askyesno("Moduł FAN", "Czy moduł ma mieć pierścień usztywniający łączący słupki?", parent=self)
    ring_w0 = float(self.holes[ring_members[0]].get("fan_support_ring_w", 1.5)) if ring_members else 1.5
    ring_h0 = float(self.holes[ring_members[0]].get("depth", 2.0)) if ring_members else 2.0
    ring_w = simpledialog.askfloat("Moduł FAN", "Szerokość pierścienia [mm]:", initialvalue=ring_w0, minvalue=0.4, parent=self) if ring_enabled else ring_w0
    if ring_enabled and ring_w is None: return
    ring_h = simpledialog.askfloat("Moduł FAN", "Grubość/wysokość pierścienia [mm]:", initialvalue=ring_h0, minvalue=0.3, parent=self) if ring_enabled else ring_h0
    if ring_enabled and ring_h is None: return
    mode_key=str(mode).strip().lower()
    mode_label="Wkręt w plastik" if mode_key.startswith("w") else ("Insert termiczny" if mode_key.startswith("i") else "Śruba przelotowa")
    effective_hole=hole_d
    if mode_label == "Wkręt w plastik":
        effective_hole=max(0.6, hole_d-0.8)
    self.push_undo_state("edycja modułu FAN")
    ca=sum(avals)/len(avals); cb=sum(bvals)/len(bvals); half=spacing/2
    role_pos={"post_fl":(-1,-1),"post_fr":(1,-1),"post_bl":(-1,1),"post_br":(1,1)}
    updates = {}; additions = []; removals = []
    for i in posts:
        h=dict(self.holes[i]); sx,sy=role_pos.get(str(h.get("group_role")),(0,0))
        h[akey]=ca+sx*half; h[bkey]=cb+sy*half
        h["w"]=post_d; h["h"]=post_d; h["radius"]=effective_hole/2; h["depth"]=post_h
        h["fan_mount_mode"]=mode_label; h["fan_nominal_hole_d"]=hole_d
        updates[i]=self.clamp_hole_position(h)
    if ring_enabled:
        ring_outer = spacing * 1.41421356237 + post_d
        if ring_members:
            ri = ring_members[0]
            rh = dict(self.holes[ri])
        else:
            rh = {
                "name":"Pierścień usztywniający FAN", "wall":wall,
                "type":"fan_support_ring", "feature_mode":"raised", "enabled":True,
                "group_id":group_id, "group_name":sample.get("group_name","FAN"), "group_role":"support_ring",
                "x":0.0, "y":0.0, "z":0.0,
            }
            ri = None
        rh[akey]=ca; rh[bkey]=cb
        rh["w"]=ring_outer; rh["h"]=ring_outer; rh["radius"]=max(ring_outer-2*ring_w,0.6)/2; rh["depth"]=ring_h
        rh["fan_support_ring_w"]=ring_w; rh["fan_support_ring_h"]=ring_h
        rh=self.clamp_hole_position(rh)
        if ri is None: additions.append(rh)
        else: updates[ri]=rh
    else:
        removals.extend(ring_members)
    _commit_hardware_hole_batch(self, updates=updates, additions=additions, removals=removals, source="hardware_tabs:fan_module")
    self.refresh_holes_tree(); self.draw_preview()
    self.write_log(f"Edytowano moduł FAN: rozstaw={spacing:g}, słupek Ø{post_d:g}, otwór Ø{effective_hole:g}, H={post_h:g}, tryb={mode_label}, pierścień={'ON' if ring_enabled else 'OFF'}")


def _ask_perpendicular_pcb_mount_parameters(self, initial=None):
    """FIX275N: parametry uchwytu małej PCB prostopadłej do panelu."""
    initial = dict(initial or {})
    title = "Uchwyt PCB prostopadle do panelu"
    def ask(key, label, default, minimum=0.1):
        value = simpledialog.askfloat(title, label, initialvalue=float(initial.get(key, default)), minvalue=minimum, parent=self)
        if value is None:
            raise KeyboardInterrupt
        return float(value)
    try:
        return {
            "kind": "perpendicular_pcb",
            "pcb_w": ask("pcb_w", "Szerokość małej płytki przy panelu [mm]:", 18.0),
            "pcb_th": ask("pcb_th", "Grubość PCB [mm]:", 1.60),
            "pcb_clearance": ask("pcb_clearance", "Luz na grubość PCB, łącznie [mm]:", 0.35, 0.0),
            "rail_th": ask("rail_th", "Grubość prowadnic [mm]:", 1.40),
            "rail_depth": ask("rail_depth", "Długość prowadnic w głąb obudowy [mm]:", 12.0),
            "side_stop_th": ask("side_stop_th", "Grubość ograniczników bocznych [mm]:", 1.40),
            "side_stop_depth": ask("side_stop_depth", "Długość ograniczników bocznych [mm]:", 5.0),
            "usb_w": ask("usb_w", "Szerokość otworu USB-C [mm]:", 9.20),
            "usb_h": ask("usb_h", "Wysokość otworu USB-C [mm]:", 3.60),
            "usb_radius": ask("usb_radius", "Promień narożników otworu USB-C [mm]:", 1.40, 0.0),
            "usb_offset": ask("usb_offset", "Przesunięcie otworu USB-C w osi poprzecznej [mm]:", 0.0, -1000.0),
        }
    except KeyboardInterrupt:
        return None

def edit_selected_perpendicular_pcb_mount(self):
    """FIX275N: edycja istniejącego uchwytu PCB bez ponownego dodawania."""
    # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (edit selected perpendicular pcb mount).")
        return
    idx = getattr(self, "editing_hole_index", None)
    if idx is None or not (0 <= idx < len(self.holes)):
        messagebox.showinfo("Uchwyt PCB", "Zaznacz dowolny element uchwytu PCB prostopadłego do panelu.")
        return
    group_id = str(self.holes[idx].get("group_id") or "")
    members = [i for i,h in enumerate(self.holes) if group_id and str(h.get("group_id") or "") == group_id]
    roles = {str(self.holes[i].get("group_role") or "") for i in members}
    if "perp_pcb_rail_top" not in roles or "perp_pcb_rail_bottom" not in roles:
        messagebox.showinfo("Uchwyt PCB", "Zaznacz element kompletnego uchwytu PCB prostopadłego do panelu.")
        return
    sample = self.holes[members[0]]
    initial = dict(sample.get("perp_pcb_params") or {})
    params = self._ask_perpendicular_pcb_mount_parameters(initial)
    if not params:
        return
    wall = str(sample.get("wall", "panel_front"))
    if wall in ["front", "back", "front_inside", "back_inside", "panel_front", "panel_back"]:
        akey, bkey = "x", "z"
    elif wall in ["left", "right", "left_inside", "right_inside"]:
        akey, bkey = "y", "z"
    else:
        akey, bkey = "x", "y"
    ca = sum(float(self.holes[i].get(akey,0)) for i in members) / len(members)
    cb = sum(float(self.holes[i].get(bkey,0)) for i in members) / len(members)
    gap = params["pcb_th"] + params["pcb_clearance"]
    rail_off = gap/2.0 + params["rail_th"]/2.0
    side_off = params["pcb_w"]/2.0 + params["side_stop_th"]/2.0
    self.push_undo_state("edycja uchwytu PCB prostopadłego")
    updates = {}
    for i in members:
        h=dict(self.holes[i]); role=str(h.get("group_role") or "")
        h[akey]=ca; h[bkey]=cb
        if role == "perp_pcb_usb_opening":
            h[akey]=ca + params["usb_offset"]
            h["w"]=params["usb_w"]; h["h"]=params["usb_h"]; h["radius"]=min(params["usb_radius"], params["usb_w"]/2, params["usb_h"]/2)
        elif role == "perp_pcb_rail_top":
            h[bkey]=cb + rail_off; h["w"]=params["pcb_w"]; h["h"]=params["rail_th"]; h["depth"]=h["feature_depth"]=params["rail_depth"]
        elif role == "perp_pcb_rail_bottom":
            h[bkey]=cb - rail_off; h["w"]=params["pcb_w"]; h["h"]=params["rail_th"]; h["depth"]=h["feature_depth"]=params["rail_depth"]
        elif role == "perp_pcb_side_left":
            h[akey]=ca - side_off; h["w"]=params["side_stop_th"]; h["h"]=gap + 2*params["rail_th"]; h["depth"]=h["feature_depth"]=params["side_stop_depth"]
        elif role == "perp_pcb_side_right":
            h[akey]=ca + side_off; h["w"]=params["side_stop_th"]; h["h"]=gap + 2*params["rail_th"]; h["depth"]=h["feature_depth"]=params["side_stop_depth"]
        h["perp_pcb_params"] = dict(params)
        updates[i]=self.clamp_hole_position(h)
    _commit_hardware_hole_batch(self, updates=updates, source="hardware_tabs:perpendicular_pcb_mount")
    self.refresh_holes_tree(); self.draw_preview()
    self.write_log("Zmieniono parametry uchwytu PCB prostopadłego do panelu.")

def _ask_parallel_usb_pcb_mount_parameters(self, initial=None):
    """FIX276T: parametry płytki USB-C 20x7 z warunkowymi pytaniami."""
    initial = dict(initial or {})
    title = "USB-C PCB równolegle do panelu — 2 słupki"

    def ask(key, label, default, minimum=0.0):
        value = simpledialog.askfloat(
            title,
            label,
            initialvalue=float(initial.get(key, default)),
            minvalue=minimum,
            parent=self,
        )
        if value is None:
            raise KeyboardInterrupt
        return float(value)

    def remembered(key, default):
        try:
            return float(initial.get(key, default))
        except Exception:
            return float(default)

    try:
        params = {
            "kind": "parallel_usb20_pcb",
            "pcb_w": ask("pcb_w", "Szerokość PCB [mm]:", 20.0, 1.0),
            "pcb_h": ask("pcb_h", "Wysokość PCB [mm]:", 7.0, 1.0),
            "hole_spacing": ask("hole_spacing", "Rozstaw osi otworów PCB [mm]:", 16.0, 1.0),
            "post_d": ask("post_d", "Średnica zewnętrzna słupków [mm]:", 5.0, 1.0),
            "post_hole_d": ask("post_hole_d", "Średnica otworu w słupku [mm]:", 2.2, 0.4),
            "post_height": ask("post_height", "Wysokość słupków od panelu [mm]:", 5.0, 0.4),
            "usb_w": ask("usb_w", "Szerokość otworu USB-C [mm]:", 9.2, 0.5),
            "usb_h": ask("usb_h", "Wysokość otworu USB-C [mm]:", 3.6, 0.5),
            "usb_radius": ask("usb_radius", "Promień narożników otworu USB-C [mm]:", 1.6, 0.0),
            "usb_offset_x": ask("usb_offset_x", "Przesunięcie otworu USB-C lewo/prawo [mm]:", 0.0, -1000.0),
            "usb_offset_y": ask("usb_offset_y", "Przesunięcie otworu USB-C góra/dół [mm]:", 0.0, -1000.0),
        }

        params["stop_enabled"] = messagebox.askyesno(
            title, "Dodać dolny ogranicznik pod PCB?", parent=self
        )
        if params["stop_enabled"]:
            params["stop_th"] = ask("stop_th", "Grubość ogranicznika [mm]:", 1.4, 0.4)
            params["stop_height"] = ask("stop_height", "Wysokość ogranicznika od panelu [mm]:", 2.0, 0.4)
        else:
            # Zachowujemy poprzednie wartości, ale nie pytamy o nie, gdy element jest wyłączony.
            params["stop_th"] = remembered("stop_th", 1.4)
            params["stop_height"] = remembered("stop_height", 2.0)

        params["bridge_enabled"] = messagebox.askyesno(
            title, "Dodać mostek łączący słupki?", parent=self
        )
        if params["bridge_enabled"]:
            params["bridge_th"] = ask("bridge_th", "Grubość mostka [mm]:", 1.4, 0.4)
            params["bridge_height"] = ask("bridge_height", "Wysokość mostka od panelu [mm]:", 2.0, 0.4)
        else:
            # Zachowujemy poprzednie wartości, ale nie pytamy o nie, gdy element jest wyłączony.
            params["bridge_th"] = remembered("bridge_th", 1.4)
            params["bridge_height"] = remembered("bridge_height", 2.0)

        if params["hole_spacing"] >= params["pcb_w"] + params["post_d"]:
            messagebox.showwarning(
                title,
                "Rozstaw słupków jest zbyt duży względem szerokości PCB. Sprawdź wymiary.",
                parent=self,
            )
        return params
    except KeyboardInterrupt:
        return None

def edit_selected_parallel_usb_pcb_mount(self):
    # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (edit selected parallel usb pcb mount).")
        return
    idx = getattr(self, "editing_hole_index", None)
    if idx is None or not (0 <= idx < len(self.holes)):
        messagebox.showinfo("USB-C PCB", "Zaznacz dowolny element uchwytu USB-C PCB 20x7.")
        return
    gid = str(self.holes[idx].get("group_id") or "")
    members = [i for i,h in enumerate(self.holes) if gid and str(h.get("group_id") or "") == gid]
    roles = {str(self.holes[i].get("group_role") or "") for i in members}
    if not {"usb20_post_left","usb20_post_right"}.issubset(roles):
        messagebox.showinfo("USB-C PCB", "Zaznacz element kompletnego uchwytu USB-C PCB 20x7.")
        return
    sample = self.holes[members[0]]
    params = self._ask_parallel_usb_pcb_mount_parameters(dict(sample.get("usb20_params") or {}))
    if not params: return
    wall = str(sample.get("wall", "panel_front"))
    if wall in ["front","back","front_inside","back_inside","panel_front","panel_back"]: akey,bkey="x","z"
    elif wall in ["left","right","left_inside","right_inside"]: akey,bkey="y","z"
    else: akey,bkey="x","y"
    ca=sum(float(self.holes[i].get(akey,0)) for i in members)/len(members)
    cb=sum(float(self.holes[i].get(bkey,0)) for i in members)/len(members)
    self.push_undo_state("edycja uchwytu USB-C PCB 20x7")
    updates = {}
    for i in members:
        h=dict(self.holes[i]); role=str(h.get("group_role") or "")
        h[akey]=ca; h[bkey]=cb
        if role=="usb20_opening":
            h[akey]=ca+params["usb_offset_x"]; h[bkey]=cb+params["usb_offset_y"]
            h["w"]=params["usb_w"]; h["h"]=params["usb_h"]; h["radius"]=min(params["usb_radius"],params["usb_w"]/2,params["usb_h"]/2)
        elif role=="usb20_post_left":
            h[akey]=ca-params["hole_spacing"]/2; h["w"]=h["h"]=params["post_d"]; h["radius"]=params["post_hole_d"]/2; h["depth"]=h["feature_depth"]=params["post_height"]
        elif role=="usb20_post_right":
            h[akey]=ca+params["hole_spacing"]/2; h["w"]=h["h"]=params["post_d"]; h["radius"]=params["post_hole_d"]/2; h["depth"]=h["feature_depth"]=params["post_height"]
        elif role=="usb20_bottom_stop":
            h[bkey]=cb-(params["pcb_h"]/2+params["stop_th"]/2); h["w"]=params["pcb_w"]+0.4; h["h"]=params["stop_th"]; h["depth"]=h["feature_depth"]=params["stop_height"]; h["enabled"]=bool(params["stop_enabled"])
        elif role=="usb20_bridge":
            h["w"]=params["hole_spacing"]; h["h"]=params["bridge_th"]; h["depth"]=h["feature_depth"]=params["bridge_height"]; h["enabled"]=bool(params["bridge_enabled"])
        h["usb20_params"]=dict(params)
        updates[i]=self.clamp_hole_position(h)
    _commit_hardware_hole_batch(self, updates=updates, source="hardware_tabs:parallel_usb_pcb_mount")
    self.refresh_holes_tree(); self.draw_preview(); self.write_log("Zmieniono parametry uchwytu USB-C PCB 20x7.")

def _ask_universal_inside_posts_parameters(self, initial=None, default_count=2):
    initial=dict(initial or {})
    title="Uniwersalne słupki montażowe inside"
    def af(key,label,default,minv=0.0):
        v=simpledialog.askfloat(title,label,initialvalue=float(initial.get(key,default)),minvalue=minv,parent=self)
        if v is None: raise KeyboardInterrupt
        return float(v)
    try:
        count=simpledialog.askinteger(title,"Liczba słupków (2 lub 4):",initialvalue=int(initial.get("count",default_count)),minvalue=2,maxvalue=4,parent=self)
        if count is None: return None
        count=2 if int(count)<4 else 4
        hole_type=simpledialog.askstring(title,"Typ środka słupka: bez otworu / pod wkręt / przelotowy / wkładka",initialvalue=str(initial.get("hole_type","pod wkręt")),parent=self)
        if hole_type is None: return None
        hole_type=hole_type.strip().lower()
        if hole_type not in ["bez otworu","pod wkręt","przelotowy","wkładka"]: hole_type="pod wkręt"
        params={"kind":"universal_inside_posts","count":count,
                "spacing_x":af("spacing_x","Rozstaw X osi słupków [mm]:",16.0,0.5),
                "spacing_y":af("spacing_y","Rozstaw Y osi słupków (dla 4) [mm]:",12.0,0.5),
                "post_d":af("post_d","Średnica zewnętrzna słupka [mm]:",5.0,1.0),
                "post_height":af("post_height","Wysokość słupka od powierzchni [mm]:",5.0,0.4),
                "hole_type":hole_type}
        if hole_type!="bez otworu":
            params["hole_d"]=af("hole_d","Średnica otworu w słupku [mm]:",2.2,0.3)
        else: params["hole_d"]=float(initial.get("hole_d",2.2))
        params["bridge_enabled"]=messagebox.askyesno(title,"Dodać mostek/ramkę łączącą słupki?",parent=self)
        if params["bridge_enabled"]:
            params["bridge_th"]=af("bridge_th","Szerokość mostka [mm]:",1.4,0.4)
            params["bridge_height"]=af("bridge_height","Wysokość mostka [mm]:",2.0,0.4)
        else:
            params["bridge_th"]=float(initial.get("bridge_th",1.4)); params["bridge_height"]=float(initial.get("bridge_height",2.0))
        return params
    except KeyboardInterrupt:
        return None

def edit_selected_universal_inside_posts(self):
    # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (edit selected universal inside posts).")
        return
    idx=getattr(self,"editing_hole_index",None)
    if idx is None or not (0<=idx<len(self.holes)):
        messagebox.showinfo("Słupki inside","Zaznacz dowolny element grupy uniwersalnych słupków."); return
    gid=str(self.holes[idx].get("group_id") or "")
    members=[i for i,h in enumerate(self.holes) if gid and str(h.get("group_id") or "")==gid]
    if not any(str(self.holes[i].get("group_role") or "").startswith("unipost_") for i in members):
        messagebox.showinfo("Słupki inside","Zaznacz grupę uniwersalnych słupków montażowych."); return
    sample=self.holes[members[0]]; old=dict(sample.get("unipost_params") or {})
    params=self._ask_universal_inside_posts_parameters(old,int(old.get("count",2) or 2))
    if not params:return
    wall=str(sample.get("wall","bottom_inside"))
    if wall in ["front","back","front_inside","back_inside","panel_front","panel_back"]: akey,bkey="x","z"
    elif wall in ["left","right","left_inside","right_inside"]: akey,bkey="y","z"
    else: akey,bkey="x","y"
    posts=[i for i in members if str(self.holes[i].get("group_role") or "").startswith("unipost_") and "bridge" not in str(self.holes[i].get("group_role") or "")]
    ca=sum(float(self.holes[i].get(akey,0)) for i in posts)/max(len(posts),1); cb=sum(float(self.holes[i].get(bkey,0)) for i in posts)/max(len(posts),1)
    pos2=[(-params["spacing_x"]/2,0),(params["spacing_x"]/2,0)]
    pos4=[(-params["spacing_x"]/2,-params["spacing_y"]/2),(params["spacing_x"]/2,-params["spacing_y"]/2),(-params["spacing_x"]/2,params["spacing_y"]/2),(params["spacing_x"]/2,params["spacing_y"]/2)]
    positions=pos2 if params["count"]==2 else pos4
    self.push_undo_state("edycja uniwersalnych słupków inside")
    updates = {}
    pindex=0
    for i in members:
        h=dict(self.holes[i]); role=str(h.get("group_role") or "")
        h[akey]=ca; h[bkey]=cb
        if role.startswith("unipost_") and "bridge" not in role:
            if pindex<len(positions):
                da,db=positions[pindex]; h[akey]=ca+da; h[bkey]=cb+db; h["enabled"]=True
                h["w"]=h["h"]=params["post_d"]; h["depth"]=h["feature_depth"]=params["post_height"]
                h["type"]="rounded" if params["hole_type"]=="bez otworu" else "fan_post_ring"
                h["radius"]=0.0 if params["hole_type"]=="bez otworu" else params["hole_d"]/2
                pindex+=1
            else: h["enabled"]=False
        elif role.startswith("unipost_bridge"):
            enabled=bool(params["bridge_enabled"])
            if params["count"]==2:
                enabled=enabled and role=="unipost_bridge_h1"
                if role=="unipost_bridge_h1": h["w"]=params["spacing_x"]; h["h"]=params["bridge_th"]
            else:
                if role in ["unipost_bridge_h1","unipost_bridge_h2"]:
                    h[bkey]=cb+(-params["spacing_y"]/2 if role.endswith("h1") else params["spacing_y"]/2); h["w"]=params["spacing_x"]; h["h"]=params["bridge_th"]
                else:
                    h[akey]=ca+(-params["spacing_x"]/2 if role.endswith("v1") else params["spacing_x"]/2); h["w"]=params["bridge_th"]; h["h"]=params["spacing_y"]
            h["enabled"]=enabled; h["depth"]=h["feature_depth"]=params["bridge_height"]
        h["unipost_params"]=dict(params); updates[i]=self.clamp_hole_position(h)
    _commit_hardware_hole_batch(self, updates=updates, source="hardware_tabs:universal_inside_posts")
    self.refresh_holes_tree(); self.draw_preview(); self.write_log("Zmieniono parametry uniwersalnych słupków inside.")

def _ask_screwless_small_pcb_parameters(self, initial=None):
    initial = dict(initial or {})
    title = "Mała PCB bez śrub — prowadnice inside"
    def af(key, label, default, minv=0.0):
        v = simpledialog.askfloat(title, label, initialvalue=float(initial.get(key, default)), minvalue=minv, parent=self)
        if v is None: raise KeyboardInterrupt
        return float(v)
    try:
        params = {
            "kind": "screwless_small_pcb",
            "pcb_w": af("pcb_w", "Szerokość PCB [mm]:", 10.0, 1.0),
            "pcb_len": af("pcb_len", "Długość PCB [mm]:", 28.0, 2.0),
            "pcb_th": af("pcb_th", "Grubość PCB [mm]:", 1.6, 0.4),
            "clearance": af("clearance", "Luz prowadnic na stronę [mm]:", 0.25, 0.0),
            "rail_th": af("rail_th", "Grubość prowadnicy [mm]:", 2.0, 0.5),
            "rail_depth": af("rail_depth", "Wysokość prowadnicy od powierzchni [mm]:", 3.0, 0.5),
            "stop_th": af("stop_th", "Grubość ogranicznika końcowego [mm]:", 2.0, 0.5),
            "stop_depth": af("stop_depth", "Wysokość ogranicznika [mm]:", 3.0, 0.5),
        }
        params["retainer_enabled"] = messagebox.askyesno(title, "Dodać dwa dociski przy końcu płytki?", parent=self)
        if params["retainer_enabled"]:
            params["retainer_w"] = af("retainer_w", "Szerokość docisku [mm]:", 3.0, 0.6)
            params["retainer_h"] = af("retainer_h", "Długość docisku na powierzchni [mm]:", 3.0, 0.6)
            params["retainer_depth"] = af("retainer_depth", "Wysokość docisku [mm]:", 4.0, 0.6)
        else:
            params["retainer_w"] = float(initial.get("retainer_w", 3.0))
            params["retainer_h"] = float(initial.get("retainer_h", 3.0))
            params["retainer_depth"] = float(initial.get("retainer_depth", 4.0))
        return params
    except KeyboardInterrupt:
        return None

def edit_selected_screwless_small_pcb_mount(self):
    # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (edit selected screwless small pcb mount).")
        return
    idx = getattr(self, "editing_hole_index", None)
    if idx is None or not (0 <= idx < len(self.holes)):
        messagebox.showinfo("Uchwyt małej PCB", "Zaznacz dowolny element grupy uchwytu małej PCB.")
        return
    gid = str(self.holes[idx].get("group_id") or "")
    members = [i for i,h in enumerate(self.holes) if gid and str(h.get("group_id") or "") == gid]
    if not any(str(self.holes[i].get("group_role") or "").startswith("spcb_") for i in members):
        messagebox.showinfo("Uchwyt małej PCB", "Zaznacz grupę prowadnic małej PCB bez śrub.")
        return
    sample = self.holes[members[0]]
    params = self._ask_screwless_small_pcb_parameters(dict(sample.get("spcb_params") or {}))
    if not params: return
    wall = str(sample.get("wall", "bottom_inside"))
    if wall in ["front","back","front_inside","back_inside","panel_front","panel_back"]: akey,bkey="x","z"
    elif wall in ["left","right","left_inside","right_inside"]: akey,bkey="y","z"
    else: akey,bkey="x","y"
    centers = [self.holes[i] for i in members if str(self.holes[i].get("group_role") or "") in ("spcb_rail_left","spcb_rail_right")]
    ca = sum(float(h.get(akey,0)) for h in centers)/max(len(centers),1)
    cb = sum(float(h.get(bkey,0)) for h in centers)/max(len(centers),1)
    rail_off = params["pcb_w"]/2 + params["clearance"] + params["rail_th"]/2
    self.push_undo_state("edycja uchwytu małej PCB bez śrub")
    updates = {}
    for i in members:
        h = dict(self.holes[i]); role = str(h.get("group_role") or "")
        h[akey]=ca; h[bkey]=cb; h["spcb_params"] = dict(params)
        if role == "spcb_rail_left":
            h[akey]=ca-rail_off; h["w"]=params["rail_th"]; h["h"]=params["pcb_len"]; h["depth"]=h["feature_depth"]=params["rail_depth"]
        elif role == "spcb_rail_right":
            h[akey]=ca+rail_off; h["w"]=params["rail_th"]; h["h"]=params["pcb_len"]; h["depth"]=h["feature_depth"]=params["rail_depth"]
        elif role == "spcb_end_stop":
            h[bkey]=cb-(params["pcb_len"]/2 + params["stop_th"]/2); h["w"]=params["pcb_w"]+2*params["clearance"]+2*params["rail_th"]; h["h"]=params["stop_th"]; h["depth"]=h["feature_depth"]=params["stop_depth"]
        elif role in ("spcb_retainer_left","spcb_retainer_right"):
            sign=-1 if role.endswith("left") else 1
            h[akey]=ca+sign*(params["pcb_w"]/2+params["clearance"]-params["retainer_w"]/2)
            h[bkey]=cb+(params["pcb_len"]/2-params["retainer_h"]/2)
            h["w"]=params["retainer_w"]; h["h"]=params["retainer_h"]; h["depth"]=h["feature_depth"]=params["retainer_depth"]; h["enabled"]=bool(params["retainer_enabled"])
        updates[i] = self.clamp_hole_position(h)
    _commit_hardware_hole_batch(self, updates=updates, source="hardware_tabs:screwless_small_pcb_mount")
    self.refresh_holes_tree(); self.draw_preview(); self.schedule_preview_update()
    self.write_log("Zmieniono parametry uchwytu małej PCB bez śrub.")

def _ask_switch_module_parameters(self, preset_name, initial=None):
    """FIX275E: parametry obu gniazd switchy przy dodawaniu i edycji."""
    initial = dict(initial or {})
    is_tact = "Tact switch 6x6" in str(preset_name)
    title = "Parametry tact switcha 6x6" if is_tact else "Parametry okrągłego mikroswitcha"
    def ask(key, label, default, minimum=0.1):
        value = simpledialog.askfloat(title, label, initialvalue=float(initial.get(key, default)), minvalue=minimum, parent=self)
        if value is None:
            raise KeyboardInterrupt
        return float(value)
    try:
        if is_tact:
            return {
                "kind": "tact6",
                "body_w": ask("body_w", "Szerokość korpusu [mm]:", 6.0),
                "body_h": ask("body_h", "Wysokość korpusu [mm]:", 6.0),
                "clearance": ask("clearance", "Luz kieszeni na stronę [mm]:", 0.10, 0.0),
                "clip_w": ask("clip_w", "Szerokość narożnego uchwytu [mm]:", 1.40),
                "clip_h": ask("clip_h", "Długość narożnego uchwytu [mm]:", 2.60),
                "clip_depth": ask("clip_depth", "Głębokość uchwytów od inside [mm]:", 3.80),
                "actuator_d": ask("actuator_d", "Średnica otworu trzpienia [mm]:", 3.80),
                "recess_d": ask("recess_d", "Średnica wgłębienia od inside [mm]:", 6.20),
                "recess_depth": ask("recess_depth", "Głębokość wgłębienia od inside [mm]:", 0.80),
            }
        body_d = ask("body_d", "Średnica kieszeni korpusu [mm]:", 6.25)
        clearance = ask("clearance", "Luz średnicy kieszeni [mm]:", 0.00, 0.0)
        socket_wall = ask("socket_wall", "Grubość ścianki pierścienia [mm]:", 1.35)
        body_depth = ask("body_depth", "Wysokość pierścienia / gniazda do inside [mm]:", 3.50)
        actuator_d = ask("actuator_d", "Średnica otworu części wciskanej [mm]:", 3.35)
        actuator_length = ask(
            "actuator_length",
            "Długość części wciskanej / kołnierza z tym otworem [mm] (outside → inside):",
            1.50,
        )
        return {
            "kind": "round_switch",
            "body_d": body_d,
            "clearance": clearance,
            "socket_wall": socket_wall,
            "body_depth": body_depth,
            # W1746B3D: wall_recess_depth jest już wartością POCHODNĄ.
            # Użytkownik steruje bezpośrednio grubością małego kołnierza od
            # zewnętrznego lica do początku większej kieszeni korpusu.
            "wall_recess_depth": max(0.0, float(initial.get("wall_recess_depth", 0.0) or 0.0)),
            "actuator_d": actuator_d,
            "actuator_length": actuator_length,
        }
    except KeyboardInterrupt:
        return None


def _ask_lightpipe_module_parameters(self, initial=None):
    """W1746B3P: dwuczęściowy CLEAR light-pipe + BLACK holder LED."""
    initial = normalize_lightpipe_params(initial)
    win = tk.Toplevel(self)
    win.title("Kontrolka / light-pipe — CLEAR + BLACK holder")
    win.transient(self)
    win.grab_set()
    win.resizable(False, False)
    frame = ttk.Frame(win, padding=10)
    frame.pack(fill="both", expand=True)

    fields = [
        ("insert_w", "Szerokość części świecącej [mm]", 8.0),
        ("insert_h", "Wysokość części świecącej [mm]", 3.0),
        ("corner_r", "Promień narożników [mm]", 1.0),
        ("clearance", "Luz otworu na stronę [mm]", 0.15),
        ("outside_projection", "Wystawanie ponad OUTSIDE [mm]", 0.30),
        ("flange_margin", "Otok/kołnierz od dołu — naddatek na stronę [mm]", 0.80),
        ("flange_th", "Grubość dolnego kołnierza [mm]", 1.00),
    ]
    vars_ = {}
    row = 0
    for key, label, default in fields:
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=3)
        var = tk.StringVar(value=f"{float(initial.get(key, default)):g}")
        ttk.Entry(frame, textvariable=var, width=14).grid(row=row, column=1, sticky="ew", pady=3)
        vars_[key] = var
        row += 1

    ttk.Separator(frame, orient="horizontal").grid(row=row, column=0, columnspan=2, sticky="ew", pady=(7, 7)); row += 1
    ttk.Label(frame, text="Podświetlenie LED", font=("TkDefaultFont", 9, "bold")).grid(row=row, column=0, columnspan=2, sticky="w", pady=(0, 4)); row += 1

    position_labels = {
        "Brak gniazda LED": "none",
        "Środek od spodu": "bottom_center",
        "LEFT — LED z lewego boku": "left",
        "RIGHT — LED z prawego boku": "right",
        "Dwa boki — LEFT + RIGHT": "both_sides",
    }
    position_reverse = {v: k for k, v in position_labels.items()}
    type_labels = {"LED 3 mm": "3mm", "LED 5 mm": "5mm", "SMD": "smd", "Własny": "custom"}
    type_reverse = {v: k for k, v in type_labels.items()}
    shape_labels = {"Okrągły": "round", "Prostokątny": "rect"}
    shape_reverse = {v: k for k, v in shape_labels.items()}

    ttk.Label(frame, text="Położenie LED").grid(row=row, column=0, sticky="w", padx=(0, 8), pady=3)
    pos_var = tk.StringVar(value=position_reverse.get(str(initial.get("led_position", "none")), "Brak gniazda LED"))
    pos_box = ttk.Combobox(frame, textvariable=pos_var, values=list(position_labels), state="readonly", width=14)
    pos_box.grid(row=row, column=1, sticky="ew", pady=3); row += 1

    ttk.Label(frame, text="Typ LED").grid(row=row, column=0, sticky="w", padx=(0, 8), pady=3)
    type_var = tk.StringVar(value=type_reverse.get(str(initial.get("led_type", "3mm")), "LED 3 mm"))
    type_box = ttk.Combobox(frame, textvariable=type_var, values=list(type_labels), state="readonly", width=14)
    type_box.grid(row=row, column=1, sticky="ew", pady=3); row += 1

    ttk.Label(frame, text="Kształt LED własnego").grid(row=row, column=0, sticky="w", padx=(0, 8), pady=3)
    shape_var = tk.StringVar(value=shape_reverse.get(str(initial.get("led_custom_shape", "round")), "Okrągły"))
    shape_box = ttk.Combobox(frame, textvariable=shape_var, values=list(shape_labels), state="readonly", width=14)
    shape_box.grid(row=row, column=1, sticky="ew", pady=3); row += 1

    led_fields = [
        ("led_size_x", "LED — średnica / szerokość [mm]", 3.0),
        ("led_size_y", "LED — wysokość [mm] (SMD/własny)", 3.0),
        ("led_clearance", "Luz gniazda LED w BLACK holderze na stronę [mm]", 0.15),
        ("led_pocket_depth", "Głębokość wejścia LED do BLACK holdera [mm]", 0.70),
        ("side_coupler_len", "CLEAR — długość krótkiego sprzęgła bocznego [mm]", 2.0),
        ("optical_tongue_th", "CLEAR — min. grubość sprzęgła bocznego [mm]", 2.40),
        ("holder_fit_clearance", "BLACK — luz względem kołnierza CLEAR [mm] (- = wcisk)", 0.10),
        ("holder_wall", "BLACK — grubość ścianek holdera [mm]", 0.80),
        ("holder_base_th", "BLACK — grubość płyty ekranującej [mm]", 1.00),
        ("holder_rim_h", "BLACK — wysokość ramki ustalającej [mm]", 0.80),
        ("holder_air_gap", "BLACK — szczelina powietrzna pod CLEAR [mm]", 0.40),
        ("holder_lock_size", "BLACK — wysunięcie lokalnych zaczepów [mm]", 0.18),
        ("holder_lock_len", "BLACK — długość lokalnych zaczepów [mm]", 1.60),
        ("holder_lock_h", "BLACK — wysokość lokalnych zaczepów [mm]", 0.40),
    ]
    for key, label, default in led_fields:
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=3)
        var = tk.StringVar(value=f"{float(initial.get(key, default)):g}")
        ttk.Entry(frame, textvariable=var, width=14).grid(row=row, column=1, sticky="ew", pady=3)
        vars_[key] = var
        row += 1

    holder_enabled_var = tk.BooleanVar(value=bool(initial.get("holder_enabled", True)))
    holder_full_bottom_var = tk.BooleanVar(value=bool(initial.get("holder_full_bottom", True)))
    holder_lock_enabled_var = tk.BooleanVar(value=bool(initial.get("holder_lock_enabled", True)))
    ttk.Checkbutton(
        frame, text="Generuj osobny BLACK holder / ekran LED", variable=holder_enabled_var
    ).grid(row=row, column=0, columnspan=2, sticky="w", pady=(5, 2))
    row += 1
    ttk.Checkbutton(
        frame, text="BLACK holder — pełne czarne dno pod CLEAR (wanienka)", variable=holder_full_bottom_var
    ).grid(row=row, column=0, columnspan=2, sticky="w", pady=(2, 2))
    row += 1
    ttk.Checkbutton(
        frame, text="BLACK holder — 4 lokalne zaczepy trzymające CLEAR", variable=holder_lock_enabled_var
    ).grid(row=row, column=0, columnspan=2, sticky="w", pady=(2, 4))
    row += 1

    info_var = tk.StringVar()
    ttk.Label(frame, textvariable=info_var, foreground="#555555", wraplength=570).grid(
        row=row, column=0, columnspan=2, sticky="w", pady=(7, 3)
    ); row += 1

    def update_hint(*_args):
        mode = position_labels.get(pos_var.get(), "none")
        typ = type_labels.get(type_var.get(), "3mm")
        if typ == "3mm":
            hint_size = "Ø3 mm"
        elif typ == "5mm":
            hint_size = "Ø5 mm"
        elif typ == "smd":
            hint_size = "prostokąt SMD (X×Y)"
        else:
            hint_size = "wymiary własne"
        if mode in {"left", "right", "both_sides"}:
            info_var.set(
                f"{hint_size}. CLEAR ma tylko krótki język optyczny po stronie INSIDE. "
                "LED i całe gniazdo są w osobnym BLACK holderze, który osłania światło na boki."
            )
        elif mode == "bottom_center":
            info_var.set(f"{hint_size}. LED od spodu jest trzymana w osobnym BLACK holderze; środek pozostaje otwarty optycznie do CLEAR.")
        else:
            info_var.set("Brak gniazda LED. Możesz nadal drukować BLACK holder jako ramkę ustalającą i ekran świetlny.")

    def apply_type_defaults(_event=None):
        typ = type_labels.get(type_var.get(), "3mm")
        if typ == "3mm":
            vars_["led_size_x"].set("3"); vars_["led_size_y"].set("3"); shape_var.set("Okrągły")
        elif typ == "5mm":
            vars_["led_size_x"].set("5"); vars_["led_size_y"].set("5"); shape_var.set("Okrągły")
        elif typ == "smd":
            vars_["led_size_x"].set("3.5"); vars_["led_size_y"].set("2.8"); shape_var.set("Prostokątny")
        update_hint()

    pos_box.bind("<<ComboboxSelected>>", update_hint)
    type_box.bind("<<ComboboxSelected>>", apply_type_defaults)
    shape_box.bind("<<ComboboxSelected>>", update_hint)
    update_hint()
    result = {"value": None}

    def accept():
        try:
            raw = {key: float(var.get().replace(",", ".")) for key, var in vars_.items()}
            raw["led_position"] = position_labels.get(pos_var.get(), "none")
            raw["led_type"] = type_labels.get(type_var.get(), "3mm")
            raw["led_custom_shape"] = shape_labels.get(shape_var.get(), "round")
            raw["holder_enabled"] = bool(holder_enabled_var.get())
            raw["holder_full_bottom"] = bool(holder_full_bottom_var.get())
            raw["holder_lock_enabled"] = bool(holder_lock_enabled_var.get())
            if raw["insert_w"] <= 0 or raw["insert_h"] <= 0:
                raise ValueError("Szerokość i wysokość muszą być > 0.")
            if raw["clearance"] < 0 or raw["outside_projection"] < 0:
                raise ValueError("Luz i wystawanie nie mogą być ujemne.")
            if raw["flange_margin"] <= 0 or raw["flange_th"] <= 0:
                raise ValueError("Kołnierz musi mieć dodatni naddatek i grubość.")
            if raw["led_size_x"] <= 0 or raw["led_size_y"] <= 0:
                raise ValueError("Wymiary LED muszą być > 0.")
            if raw["led_clearance"] < 0 or raw["led_pocket_depth"] < 0:
                raise ValueError("Luz i głębokość gniazda LED nie mogą być ujemne.")
            if raw["side_coupler_len"] <= 0 or raw["optical_tongue_th"] <= 0:
                raise ValueError("Transparentne sprzęgło boczne musi mieć dodatnią długość i grubość.")
            if raw["holder_fit_clearance"] < -0.15:
                raise ValueError("Wcisk BLACK holdera nie może być większy niż 0,15 mm na stronę.")
            if raw["holder_wall"] <= 0 or raw["holder_base_th"] <= 0 or raw["holder_rim_h"] <= 0:
                raise ValueError("Wymiary BLACK holdera muszą być dodatnie.")
            if raw["holder_air_gap"] < 0:
                raise ValueError("Szczelina powietrzna pod CLEAR nie może być ujemna.")
            if raw["holder_lock_size"] < 0 or raw["holder_lock_len"] <= 0 or raw["holder_lock_h"] <= 0:
                raise ValueError("Wymiary lokalnych zaczepów BLACK holdera są nieprawidłowe.")
            result["value"] = normalize_lightpipe_params(raw)
            win.destroy()
        except Exception as exc:
            messagebox.showerror("Parametry light-pipe", str(exc), parent=win)

    buttons = ttk.Frame(frame)
    buttons.grid(row=row, column=0, columnspan=2, sticky="e", pady=(8, 0))
    ttk.Button(buttons, text="Anuluj", command=win.destroy).pack(side="right", padx=(5, 0))
    ttk.Button(buttons, text="Zastosuj", command=accept).pack(side="right")
    win.bind("<Return>", lambda _e: accept())
    win.bind("<Escape>", lambda _e: win.destroy())
    try:
        win.wait_visibility(); win.focus_force()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.wait_window(win)
    return result["value"]


def _selected_lightpipe_context(self):
    idx = getattr(self, "editing_hole_index", None)
    if idx is None or not (0 <= idx < len(self.holes)):
        return None
    sample = self.holes[idx]
    gid = str(sample.get("group_id") or "")
    members = [i for i, h in enumerate(self.holes) if gid and str(h.get("group_id") or "") == gid]
    if not members:
        members = [idx]
    if not any(
        str(self.holes[i].get("group_role") or "") == "lightpipe_opening"
        or str((self.holes[i].get("lightpipe_params") or {}).get("kind") or "") == LIGHTPIPE_KIND
        for i in members
    ):
        return None
    opening_idx = next((i for i in members if str(self.holes[i].get("group_role") or "") == "lightpipe_opening"), members[0])
    return {"index": idx, "opening_index": opening_idx, "members": members, "sample": self.holes[opening_idx]}


@_hardware_hole_transaction("hardware_tabs:_apply_lightpipe_params_to_group")
def _apply_lightpipe_params_to_group(self, context, params):
    params = normalize_lightpipe_params(params)
    ow, oh, radius = lightpipe_opening_geometry(params)
    for i in context["members"]:
        h = dict(_hardware_holes(self)[i])
        h["lightpipe_params"] = dict(params)
        if str(h.get("group_role") or "") == "lightpipe_opening":
            h["type"] = "rounded"
            h["feature_mode"] = "cut"
            h["w"] = ow; h["h"] = oh; h["radius"] = radius
            h["depth"] = h["feature_depth"] = max(float(h.get("feature_depth", 1.0) or 1.0), 1.0)
            h["enabled"] = True
        _hardware_holes(self)[i] = self.clamp_hole_position(h)
    return params


def edit_selected_lightpipe_module(self):
    """W1746B3H: edycja geometrii otworu i osobnej wkładki z jednego zestawu parametrów."""
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany (edit light-pipe).")
        return
    ctx = self._selected_lightpipe_context()
    if not ctx:
        messagebox.showinfo("Kontrolka / light-pipe", "Zaznacz otwór należący do presetu light-pipe.", parent=self)
        return
    initial = resolve_lightpipe_params(self.holes[i] for i in ctx["members"])
    params = self._ask_lightpipe_module_parameters(initial)
    if not params:
        return
    self.push_undo_state("edycja kontrolki light-pipe")
    self._apply_lightpipe_params_to_group(ctx, params)
    self.refresh_holes_tree(); self.draw_preview()
    try: self.invalidate_preview_cache()
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try: self.request_preview_refresh(reason="lightpipe_edit", immediate=True)
    except Exception:
        try: self.schedule_preview_update()
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.write_log("Zmieniono parametry kontrolki / light-pipe.")


def open_selected_lightpipe_insert_in_openscad(self):
    """W1746B3J: otwórz samą zaznaczoną wkładkę jako osobny model OpenSCAD."""
    ctx = self._selected_lightpipe_context()
    if not ctx:
        messagebox.showinfo("OpenSCAD light-pipe", "Zaznacz otwór presetu light-pipe.", parent=self)
        return
    params = resolve_lightpipe_params(self.holes[i] for i in ctx["members"])
    wall = str(ctx["sample"].get("wall") or "front")
    try:
        project = self.get_project_params_snapshot()
    except Exception:
        project = {}
    wall_th = wall_thickness_for_lightpipe(project, wall)
    try:
        fn = int(float(project.get("fn", 64) or 64))
    except Exception:
        fn = 64
    group_name = str(ctx["sample"].get("group_name") or "lightpipe").strip()
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", group_name).strip("_") or "lightpipe"
    try:
        out_dir = Path(self.get_output_dir()) / "scad"
    except Exception:
        out_dir = Path("output") / "scad"
    io_fs.ensure_directory(out_dir, parents=True, exist_ok=True)
    scad_path = out_dir / f"{safe}_CLEAR_BLACK_preview.scad"
    io_fs.save_text(scad_path, make_lightpipe_pair_scad(params, wall_th, fn=fn), encoding='utf-8')
    try:
        opener = self.get_openscad_gui_executable() if hasattr(self, "get_openscad_gui_executable") else self.get_openscad_executable()
        if not opener:
            raise RuntimeError("Nie znaleziono programu OpenSCAD.")
        subprocess.Popen([str(opener), str(scad_path)], shell=False)
        self.write_log(f"OpenSCAD: komplet CLEAR + BLACK holder: {scad_path}")
    except Exception as exc:
        messagebox.showerror("OpenSCAD light-pipe", str(exc), parent=self)


def export_selected_lightpipe_insert_stl(self):
    """W1746B3H: eksport osobnej przezroczystej wkładki wybranego presetu do STL."""
    ctx = self._selected_lightpipe_context()
    if not ctx:
        messagebox.showinfo("Eksport light-pipe", "Zaznacz otwór presetu light-pipe.", parent=self)
        return
    params = resolve_lightpipe_params(self.holes[i] for i in ctx["members"])
    wall = str(ctx["sample"].get("wall") or "front")
    try:
        project = self.get_project_params_snapshot()
    except Exception:
        project = {}
    wall_th = wall_thickness_for_lightpipe(project, wall)
    try:
        fn = int(float(project.get("fn", 64) or 64))
    except Exception:
        fn = 64
    group_name = str(ctx["sample"].get("group_name") or "lightpipe").strip()
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", group_name).strip("_") or "lightpipe"
    try:
        output_var = getattr(self, "output_dir_var", None)
        default_dir = str(output_var.get() or "") if output_var is not None else ""
    except Exception:
        default_dir = ""
    target = filedialog.asksaveasfilename(
        parent=self,
        title="Eksport LIGHTPIPE_CLEAR STL",
        initialdir=default_dir or None,
        initialfile=f"{safe}_CLEAR.stl",
        defaultextension=".stl",
        filetypes=[("STL", "*.stl")],
    )
    if not target:
        return
    stl_path = Path(target)
    scad_path = stl_path.with_suffix(".scad")
    io_fs.save_text(scad_path, make_lightpipe_scad(params, wall_th, fn=fn), encoding='utf-8')
    openscad = self.get_openscad_executable()
    if not openscad:
        messagebox.showwarning(
            "Eksport light-pipe",
            f"Zapisano SCAD:\n{scad_path}\n\nNie znaleziono OpenSCAD — STL nie został wygenerowany.",
            parent=self,
        )
        return
    try:
        result = self.run_openscad_stl_export(
            openscad, scad_path, stl_path, timeout=600,
            stage_text="Generowanie LIGHTPIPE_CLEAR STL",
        )
        if result and int(getattr(result, "returncode", 1)) == 0 and stl_path.exists():
            self.write_log(f"OK: wyeksportowano LIGHTPIPE_CLEAR: {stl_path}")
            messagebox.showinfo(
                "Eksport light-pipe",
                f"Gotowe.\n\nŚcianka: {wall_th:g} mm\nSTL: {stl_path}\nSCAD: {scad_path}",
                parent=self,
            )
        else:
            err = (getattr(result, "stderr", "") or getattr(result, "stdout", "") or "Błąd OpenSCAD") if result else "Błąd OpenSCAD"
            messagebox.showerror("Eksport light-pipe", str(err)[:1600], parent=self)
    except Exception as exc:
        self.log_exception("export_selected_lightpipe_insert_stl", exc)
        messagebox.showerror("Eksport light-pipe", str(exc), parent=self)

def export_selected_lightpipe_holder_stl(self):
    """W1746B3P: eksport czarnej oprawki LED jako osobnego STL."""
    ctx = self._selected_lightpipe_context()
    if not ctx:
        messagebox.showinfo("Eksport BLACK holder", "Zaznacz otwór presetu light-pipe.", parent=self)
        return
    params = resolve_lightpipe_params(self.holes[i] for i in ctx["members"])
    if not bool(params.get("holder_enabled", True)):
        messagebox.showinfo("Eksport BLACK holder", "BLACK holder jest wyłączony w parametrach tej kontrolki.", parent=self)
        return
    wall = str(ctx["sample"].get("wall") or "front")
    try:
        project = self.get_project_params_snapshot()
    except Exception:
        project = {}
    wall_th = wall_thickness_for_lightpipe(project, wall)
    try:
        fn = int(float(project.get("fn", 64) or 64))
    except Exception:
        fn = 64
    group_name = str(ctx["sample"].get("group_name") or "lightpipe").strip()
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", group_name).strip("_") or "lightpipe"
    try:
        output_var = getattr(self, "output_dir_var", None)
        default_dir = str(output_var.get() or "") if output_var is not None else ""
    except Exception:
        default_dir = ""
    target = filedialog.asksaveasfilename(
        parent=self, title="Eksport LED_HOLDER_BLACK STL", initialdir=default_dir or None,
        initialfile=f"{safe}_BLACK_HOLDER.stl", defaultextension=".stl", filetypes=[("STL", "*.stl")],
    )
    if not target:
        return
    stl_path = Path(target); scad_path = stl_path.with_suffix(".scad")
    io_fs.save_text(scad_path, make_lightpipe_holder_scad(params, wall_th, fn=fn), encoding='utf-8')
    openscad = self.get_openscad_executable()
    if not openscad:
        messagebox.showwarning("Eksport BLACK holder", f"Zapisano SCAD:\n{scad_path}\n\nNie znaleziono OpenSCAD — STL nie został wygenerowany.", parent=self)
        return
    try:
        result = self.run_openscad_stl_export(
            openscad, scad_path, stl_path, timeout=600, stage_text="Generowanie LED_HOLDER_BLACK STL",
        )
        if result and int(getattr(result, "returncode", 1)) == 0 and stl_path.exists():
            self.write_log(f"OK: wyeksportowano LED_HOLDER_BLACK: {stl_path}")
            messagebox.showinfo("Eksport BLACK holder", f"Gotowe.\n\nSTL: {stl_path}\nSCAD: {scad_path}", parent=self)
        else:
            stderr = str(getattr(result, "stderr", "") or "") if result else ""
            raise RuntimeError(stderr.strip() or "OpenSCAD nie utworzył pliku STL.")
    except Exception as exc:
        self.log_exception("export_selected_lightpipe_holder_stl", exc)
        messagebox.showerror("Eksport BLACK holder", str(exc), parent=self)

@_hardware_hole_transaction("hardware_tabs:edit_selected_switch_module")
def edit_selected_switch_module(self):
    """FIX275E: edycja istniejącego, zgrupowanego modułu switcha."""
    # FIX278W45: globalna blokada projektu obejmuje również tę ścieżkę edycji.
    if self._project_edit_is_locked():
        self.write_log("Operacja zablokowana: projekt jest zablokowany przed zmianami (edit selected switch module).")
        return
    idx = getattr(self, "editing_hole_index", None)
    if idx is None or not (0 <= idx < len(_hardware_holes(self))):
        messagebox.showinfo("Moduł switcha", "Zaznacz dowolny element gniazda switcha.")
        return
    sample = _hardware_holes(self)[idx]
    gid = str(sample.get("group_id") or "")
    members = [i for i,h in enumerate(_hardware_holes(self)) if gid and str(h.get("group_id") or "") == gid]
    roles = [str(_hardware_holes(self)[i].get("group_role") or "") for i in members]
    is_tact = any(r.startswith("tact6_") for r in roles)
    is_round = any(r.startswith("round_switch_") for r in roles)
    if not (is_tact or is_round):
        messagebox.showinfo("Moduł switcha", "Zaznacz element kompletnego gniazda tact switcha lub okrągłego mikroswitcha.")
        return
    # W1746B3E: karta zaznaczenia i edytor Switch korzystają z dokładnie
    # tego samego źródła parametrów. Dla okrągłego switcha kanoniczna długość
    # jest rozwiązywana z członu otworu części wciskanej, z fallbackiem dla
    # starszych projektów.
    if is_round:
        initial = resolve_round_switch_params(_hardware_holes(self)[i] for i in members)
    else:
        initial = {}
        for i in members:
            candidate = _hardware_holes(self)[i].get("switch_params")
            if isinstance(candidate, dict) and candidate:
                initial = dict(candidate)
                break
    preset_name = "Tact switch 6x6" if is_tact else "Mikroswitch okrągły"
    params = self._ask_switch_module_parameters(preset_name, initial)
    if not params:
        return
    self.push_undo_state("edycja parametrów switcha")
    # środek grupy bierzemy z otworu głównego, aby geometria nie przesunęła się.
    center = None
    for i in members:
        r=str(_hardware_holes(self)[i].get("group_role") or "")
        if r in ("tact6_actuator_hole", "round_switch_actuator_hole"):
            center=dict(_hardware_holes(self)[i]); break
    center = center or dict(sample)
    wall=str(center.get("wall","front"))
    if is_round:
        try:
            project_params = self.get_project_params_snapshot()
        except Exception:
            project_params = {}
        derived_recess, _effective_collar = recess_depth_for_collar(
            project_params, wall, params.get("actuator_length", 0.0)
        )
        params["wall_recess_depth"] = derived_recess
    if wall in ["front","back","front_inside","back_inside","panel_front","panel_back"]: akey,bkey="x","z"
    elif wall in ["left","right","left_inside","right_inside"]: akey,bkey="y","z"
    else: akey,bkey="x","y"
    ca=float(center.get(akey,0)); cb=float(center.get(bkey,0))
    for i in members:
        h=dict(_hardware_holes(self)[i]); role=str(h.get("group_role") or "")
        h["switch_params"]=dict(params)
        if is_tact:
            cavity_w=params["body_w"]+2*params["clearance"]
            cavity_h=params["body_h"]+2*params["clearance"]
            if role=="tact6_actuator_hole":
                h[akey]=ca; h[bkey]=cb; h["w"]=h["h"]=params["actuator_d"]; h["radius"]=params["actuator_d"]/2
            elif role=="tact6_inner_recess":
                h[akey]=ca; h[bkey]=cb; h["w"]=h["h"]=params["recess_d"]; h["radius"]=params["recess_d"]/2; h["depth"]=h["feature_depth"]=params["recess_depth"]
            elif role.startswith("tact6_clip_"):
                sx=-1 if role.endswith(("lt","ld")) else 1
                sy=1 if role.endswith(("lt","pt")) else -1
                h[akey]=ca+sx*(cavity_w/2+params["clip_w"]/2)
                h[bkey]=cb+sy*(cavity_h/2+params["clip_h"]/2)
                h["w"]=params["clip_w"]; h["h"]=params["clip_h"]; h["radius"]=min(0.45,params["clip_w"]/3,params["clip_h"]/3); h["depth"]=h["feature_depth"]=params["clip_depth"]
        else:
            body_d=params["body_d"]+params["clearance"]
            outer_d=body_d+2*params["socket_wall"]
            if role=="round_switch_socket_ring":
                h[akey]=ca; h[bkey]=cb; h["w"]=h["h"]=outer_d; h["radius"]=body_d/2; h["depth"]=h["feature_depth"]=params["body_depth"]
            elif role=="round_switch_body_recess":
                # W1746B3B: lokalny counterbore od inside zmniejsza efektywną
                # grubość ściany pod korpusem, dzięki czemu trzpień może wystawać.
                h[akey]=ca; h[bkey]=cb; h["w"]=h["h"]=body_d; h["radius"]=0.0
                h["feature_mode"]="recess"; h["panel_feature_side"]="inside"
                h["depth"]=h["feature_depth"]=params["wall_recess_depth"]
                h["enabled"]=bool(params["wall_recess_depth"] > 1e-6)
            elif role=="round_switch_actuator_hole":
                h[akey]=ca; h[bkey]=cb; h["w"]=h["h"]=params["actuator_d"]; h["radius"]=params["actuator_d"]/2; h["round_switch_actuator_length"]=params["actuator_length"]
        _hardware_holes(self)[i]=self.clamp_hole_position(h)

    # W1746B3B: starsze projekty mają tylko pierścień + otwór trzpienia.
    # Po pierwszej edycji dokładamy brakujący człon wgłębienia do tej samej grupy,
    # zamiast wymagać ponownego wstawienia presetu. Przy głębokości 0 jest wyłączony.
    if is_round and not any(str(_hardware_holes(self)[i].get("group_role") or "") == "round_switch_body_recess" for i in members):
        socket_idx = next((i for i in members if str(_hardware_holes(self)[i].get("group_role") or "") == "round_switch_socket_ring"), None)
        template = dict(_hardware_holes(self)[socket_idx] if socket_idx is not None else center)
        body_d = params["body_d"] + params["clearance"]
        group_name = str(template.get("group_name") or sample.get("group_name") or "Mikroswitch okrągły")
        recess = dict(template)
        recess.update({
            "name": f"{group_name} — zagłębienie korpusu w ściance",
            "type": "circle",
            "feature_mode": "recess",
            "depth": params["wall_recess_depth"],
            "feature_depth": params["wall_recess_depth"],
            "panel_feature_side": "inside",
            "radius": 0.0,
            "w": body_d,
            "h": body_d,
            "enabled": bool(params["wall_recess_depth"] > 1e-6),
            "group_role": "round_switch_body_recess",
            "switch_params": dict(params),
            "round_switch_fixed_geometry": True,
            "round_switch_actuator_length": 0.0,
        })
        recess[akey]=ca; recess[bkey]=cb
        _hardware_holes(self).append(self.clamp_hole_position(recess))

    if is_round:
        # W1746B3F: Edycja Switch i karta „Parametry zaznaczenia” nie tylko
        # zapisują to samo pole, ale uruchamiają też tę samą normalizację
        # geometrii stopniowanego otworu. Import lokalny unika sprzężenia modułów UI.
        try:
            from caselab_ui.preview.selected_dimension_overlay import _apply_round_switch_actuator_length
            _apply_round_switch_actuator_length(self, idx, float(params.get("actuator_length", 0.0)))
        except Exception as exc:
            self.write_log(f"Ostrzeżenie synchronizacji geometrii switcha: {exc}")

    self.refresh_holes_tree()
    self.draw_preview()
    # W1746B3F: wcześniej schedule_preview_update() odświeżało lekką warstwę,
    # lecz cache dokładnego SCAD pozostawał stary aż do kliknięcia „Zastosuj”
    # w karcie parametrów. Teraz zapis w Edycji Switch wykonuje dokładnie ten
    # sam invalidation + immediate refresh co karta zaznaczenia.
    try:
        self.invalidate_preview_cache()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.request_preview_refresh(reason="switch_module_edit", immediate=True)
    except Exception:
        try:
            self.schedule_preview_update()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.write_log("Zmieniono parametry modułu switcha.")
